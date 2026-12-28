import Foundation

/// Submission and note-edit orchestration. The idempotency key is generated
/// and persisted before the first POST, then reused for every retry.
public actor HandoverCoordinator {
    private let api: APIClient
    private let authorized: AuthorizedClient
    private let drafts: DraftStore

    public init(api: APIClient, authorized: AuthorizedClient, drafts: DraftStore) {
        self.api = api
        self.authorized = authorized
        self.drafts = drafts
    }

    public func submit(pickup: Pickup, maxAttempts: Int = 3) async -> SubmitOutcome {
        guard var draft = await drafts.draft(for: pickup.id) else {
            return .blocked("missing_tubes")
        }
        if let receipt = draft.receipt {
            return .already(receipt)
        }
        if let reason = DraftStore.blockReason(pickup: pickup, draft: draft) {
            return .blocked(reason)
        }
        if pickup.isReadOnly && !(draft.idempotencyKey != nil && !draft.scanned.isEmpty) {
            return .blocked("read_only")
        }
        if draft.idempotencyKey == nil {
            draft.idempotencyKey = "jj-" + UUID().uuidString.lowercased()
            draft.expectedVersion = draft.baseVersion
            await drafts.save(draft, pickupID: pickup.id)
        }
        let key = draft.idempotencyKey ?? ""
        let body = HandoverRequest(pickupID: pickup.id,
                                   tubeCodes: draft.scanned.sorted(),
                                   exceptions: exceptions(for: pickup, draft: draft),
                                   note: draft.note,
                                   expectedVersion: draft.expectedVersion)
        guard let bodyData = try? JSONEncoder().encode(body) else {
            return .failed(message: "encode_failed")
        }
        let url = api.url("v1/handovers")
        var lastStatus: Int?
        for attempt in 0..<maxAttempts {
            do {
                let result = try await authorized.send(method: "POST", url: url,
                                                       headers: ["Idempotency-Key": key],
                                                       body: bodyData, retryTransient: false)
                lastStatus = result.status
                switch result.status {
                case 200, 201:
                    if let envelope = try? JSONDecoder().decode(HandoverEnvelope.self, from: result.data) {
                        var updated = draft
                        updated.receipt = envelope.receipt
                        await drafts.save(updated, pickupID: pickup.id)
                        return result.status == 201 ? .created(envelope.receipt) : .replayed(envelope.receipt)
                    }
                    return .failed(message: "bad_receipt_payload")
                case 412:
                    if let envelope = try? JSONDecoder().decode(ErrorEnvelope.self, from: result.data),
                       let current = envelope.current {
                        var updated = draft
                        updated.baseVersion = current.version
                        updated.expectedVersion = current.version
                        await drafts.save(updated, pickupID: pickup.id)
                        return .conflict(current)
                    }
                    return .failed(message: "precondition_failed")
                case 429, 503:
                    let fallback: Double = result.status == 429 ? 1.0 : 0.25
                    let seconds = RetryPolicy.seconds(from: result, fallback: fallback)
                    if attempt < maxAttempts - 1 {
                        try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
                    }
                case 422:
                    return .blocked("server_validation")
                case 409:
                    if let envelope = try? JSONDecoder().decode(ErrorEnvelope.self, from: result.data),
                       let current = envelope.current {
                        var updated = draft
                        updated.baseVersion = current.version
                        updated.expectedVersion = current.version
                        await drafts.save(updated, pickupID: pickup.id)
                        return .conflict(current)
                    }
                    return .failed(message: "conflict")
                default:
                    return .failed(message: "http_" + String(result.status))
                }
            } catch {
                lastStatus = nil
                if attempt < maxAttempts - 1 {
                    try? await Task.sleep(nanoseconds: 50_000_000)
                }
            }
        }
        return .failed(message: "retries_exhausted_status_" + (lastStatus.map { String($0) } ?? "none"))
    }

    public func patchNote(pickupID: String, pickup: Pickup) async -> PatchOutcome {
        guard var draft = await drafts.draft(for: pickupID) else {
            return .failed(message: "no_draft")
        }
        guard let body = try? JSONEncoder().encode(PatchRequest(note: draft.note)) else {
            return .failed(message: "encode_failed")
        }
        let ifMatch = "\"" + String(draft.baseVersion) + "\""
        let url = api.url("v1/pickups/" + pickupID)
        do {
            let result = try await authorized.send(method: "PATCH", url: url,
                                                   headers: ["If-Match": ifMatch],
                                                   body: body, retryTransient: false)
            if result.status == 200,
               let envelope = try? JSONDecoder().decode(PickupEnvelope.self, from: result.data) {
                draft.baseVersion = envelope.pickup.version
                await drafts.save(draft, pickupID: pickupID)
                return .ok(envelope.pickup)
            }
            if result.status == 412,
               let envelope = try? JSONDecoder().decode(ErrorEnvelope.self, from: result.data),
               let current = envelope.current {
                draft.baseVersion = current.version
                // Keep the local note: only the known version moves forward.
                await drafts.save(draft, pickupID: pickupID)
                return .conflict(current)
            }
            return .failed(message: "http_" + String(result.status))
        } catch {
            return .failed(message: error.localizedDescription)
        }
    }

    private func exceptions(for pickup: Pickup, draft: PickupDraft) -> [HandoverException] {
        let expected = Set(pickup.tubeCodes)
        return draft.scanned.sorted().compactMap { code -> HandoverException? in
            guard !expected.contains(code),
                  let reason = draft.reasons[code],
                  !reason.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                return nil
            }
            return HandoverException(tubeCode: code, reason: reason)
        }
    }
}

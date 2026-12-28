import Foundation

/// Per-pickup drafts persisted as JSON in Application Support. Every mutation
/// is written atomically so a killed process still resumes from disk.
public actor DraftStore {
    private let fileURL: URL
    private var drafts: [String: PickupDraft]
    private let decoder = JSONDecoder()
    private let encoder = JSONEncoder()

    public init(fileURL: URL) {
        self.fileURL = fileURL
        if let data = try? Data(contentsOf: fileURL),
           let decoded = try? JSONDecoder().decode([String: PickupDraft].self, from: data) {
            drafts = decoded
        } else {
            drafts = [:]
        }
    }

    private func persist() {
        try? FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(),
                                                 withIntermediateDirectories: true)
        if let data = try? encoder.encode(drafts) {
            try? data.write(to: fileURL, options: .atomic)
        }
    }

    public func draft(for pickupID: String) -> PickupDraft? {
        drafts[pickupID]
    }

    @discardableResult
    public func open(pickup: Pickup) -> PickupDraft {
        var draft: PickupDraft
        if var existing = drafts[pickup.id] {
            existing.baseVersion = pickup.version
            if existing.expectedVersion == nil { existing.expectedVersion = pickup.version }
            draft = existing
        } else {
            draft = PickupDraft.fresh(for: pickup)
        }
        drafts[pickup.id] = draft
        persist()
        return draft
    }

    public func applyScan(pickup: Pickup, tubeCode: String) -> ScanResult {
        guard var draft = drafts[pickup.id] else {
            return ScanResult(accepted: false, outcome: .unknownPickup)
        }
        if pickup.isReadOnly {
            return ScanResult(accepted: false, outcome: .readOnly)
        }
        let code = tubeCode.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !code.isEmpty else { return ScanResult(accepted: false, outcome: .duplicate) }
        if draft.scanned.contains(code) {
            return ScanResult(accepted: false, outcome: .duplicate)
        }
        draft.scanned.append(code)
        let expected = Set(pickup.tubeCodes)
        let outcome: ScanOutcome
        if expected.contains(code) {
            outcome = .added
        } else {
            draft.reasons[code] = draft.reasons[code] ?? ""
            outcome = .unexpected
        }
        drafts[pickup.id] = draft
        persist()
        return ScanResult(accepted: true, outcome: outcome)
    }

    public func setReason(pickup: Pickup, tubeCode: String, reason: String) {
        guard var draft = drafts[pickup.id],
              draft.scanned.contains(tubeCode),
              !pickup.tubeCodes.contains(tubeCode) else { return }
        draft.reasons[tubeCode] = reason
        drafts[pickup.id] = draft
        persist()
    }

    public func setNote(pickupID: String, note: String) {
        guard var draft = drafts[pickupID] else { return }
        draft.note = note
        drafts[pickupID] = draft
        persist()
    }

    public func save(_ draft: PickupDraft, pickupID: String) {
        drafts[pickupID] = draft
        persist()
    }

    public static func blockReason(pickup: Pickup, draft: PickupDraft) -> String? {
        let expected = Set(pickup.tubeCodes)
        let scanned = Set(draft.scanned)
        if !expected.subtracting(scanned).isEmpty { return "missing_tubes" }
        for tube in scanned.subtracting(expected) {
            let reason = (draft.reasons[tube] ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            if reason.isEmpty { return "exception_reason_required" }
        }
        return nil
    }

    public func blockReason(for pickup: Pickup) -> String? {
        guard let draft = drafts[pickup.id] else { return "missing_tubes" }
        return DraftStore.blockReason(pickup: pickup, draft: draft)
    }
}

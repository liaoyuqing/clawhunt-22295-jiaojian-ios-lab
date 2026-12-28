import Foundation

/// r0 prototype: drafts live in memory only. Scans are appended without
/// deduplication, nothing blocks submit, and nothing survives a relaunch.
actor DraftStore {
    private var drafts: [String: PickupDraft] = [:]

    init(fileURL: URL) {
        _ = fileURL
    }

    func draft(for pickupID: String) -> PickupDraft? {
        drafts[pickupID]
    }

    @discardableResult
    func open(pickup: Pickup) -> PickupDraft {
        var draft = drafts[pickup.id] ?? PickupDraft.fresh(for: pickup)
        draft.baseVersion = pickup.version
        drafts[pickup.id] = draft
        return draft
    }

    func applyScan(pickup: Pickup, tubeCode: String) -> ScanResult {
        guard var draft = drafts[pickup.id] else {
            return ScanResult(accepted: false, outcome: .unknownPickup)
        }
        let code = tubeCode.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !code.isEmpty else { return ScanResult(accepted: false, outcome: .duplicate) }
        draft.scanned.append(code)
        let expected = Set(pickup.tubeCodes)
        if !expected.contains(code) {
            draft.reasons[code] = draft.reasons[code] ?? ""
        }
        drafts[pickup.id] = draft
        return ScanResult(accepted: true, outcome: expected.contains(code) ? .added : .unexpected)
    }

    func setReason(pickup: Pickup, tubeCode: String, reason: String) {
        guard var draft = drafts[pickup.id] else { return }
        draft.reasons[tubeCode] = reason
        drafts[pickup.id] = draft
    }

    func setNote(pickupID: String, note: String) {
        guard var draft = drafts[pickupID] else { return }
        draft.note = note
        drafts[pickupID] = draft
    }

    func save(_ draft: PickupDraft, pickupID: String) {
        drafts[pickupID] = draft
    }

    static func blockReason(pickup: Pickup, draft: PickupDraft) -> String? {
        nil
    }

    func blockReason(for pickup: Pickup) -> String? {
        nil
    }
}

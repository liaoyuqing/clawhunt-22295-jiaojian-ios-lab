import Foundation

/// r0 prototype: builds a local receipt string without calling any API.
actor HandoverCoordinator {
    private let drafts: DraftStore

    init(drafts: DraftStore) {
        self.drafts = drafts
    }

    func submit(pickup: Pickup, maxAttempts: Int = 3) async -> SubmitOutcome {
        guard let draft = await drafts.draft(for: pickup.id) else {
            return .blocked("missing_tubes")
        }
        let receipt = Receipt(receiptID: "LOCAL-0001",
                              pickupID: pickup.id,
                              tubeCodes: draft.scanned,
                              exceptions: [],
                              note: draft.note,
                              acceptedAt: "本地原型，未提交接口",
                              pickupVersion: pickup.version)
        var updated = draft
        updated.receipt = receipt
        await drafts.save(updated, pickupID: pickup.id)
        return .created(receipt)
    }

    func patchNote(pickupID: String, pickup: Pickup) async -> PatchOutcome {
        .failed(message: "r0 原型没有备注接口")
    }
}

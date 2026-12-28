import Foundation
import SwiftUI

@MainActor
public final class AppModel: ObservableObject {
    @Published public var visible: [Pickup] = []
    @Published public var searchText: String = ""
    @Published public var siteFilter: String? = nil
    @Published public var selected: Pickup?
    @Published public var draft: PickupDraft?
    @Published public var isLoading = false
    @Published public var loadError: String?
    @Published public var banner: String?
    @Published public var isSubmitting = false
    @Published public var showScanner = false
    @Published public var scanMessage: String?
    @Published public var receipt: Receipt?
    @Published public var showReceipt = false
    @Published public var showConflict = false
    @Published public var conflictMessage = ""

    private let repository: PickupRepository
    private let drafts: DraftStore
    private let coordinator: HandoverCoordinator

    public init(baseURL: URL, bootstrapRefreshCode: String) {
        let api = APIClient(baseURL: baseURL)
        let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? FileManager.default.temporaryDirectory
        let folder = support.appendingPathComponent("JiaoJianLab", isDirectory: true)
        let refreshStore = RefreshCodeStore(fileURL: folder.appendingPathComponent("refresh-code.txt"))
        let session = SessionActor(api: api, refreshCodeStore: refreshStore,
                                   bootstrapRefreshCode: bootstrapRefreshCode)
        let authorized = AuthorizedClient(api: api, session: session)
        let pageCache = PageCacheStore(fileURL: folder.appendingPathComponent("page-cache.json"))
        self.repository = PickupRepository(api: api, authorized: authorized, pageCache: pageCache)
        let draftStore = DraftStore(fileURL: folder.appendingPathComponent("drafts.json"))
        self.drafts = draftStore
        self.coordinator = HandoverCoordinator(api: api, authorized: authorized, drafts: draftStore)
    }

    public func loadList() {
        let site = siteFilter
        let query = searchText
        isLoading = true
        loadError = nil
        Task { [weak self] in
            guard let self else { return }
            do {
                _ = try await self.repository.list(site: site, query: query)
                let rows = await self.repository.currentVisible()
                self.visible = rows
                self.isLoading = false
            } catch {
                self.loadError = "列表加载失败：" + error.localizedDescription
                self.isLoading = false
            }
        }
    }

    public func open(_ pickup: Pickup) {
        Task { [weak self] in
            guard let self else { return }
            do {
                let fresh = try await self.repository.detail(id: pickup.id)
                let restored = await self.drafts.open(pickup: fresh)
                self.selected = fresh
                self.draft = restored
                self.receipt = restored.receipt
                self.banner = nil
                self.scanMessage = nil
            } catch {
                self.selected = pickup
                let local = await self.drafts.draft(for: pickup.id)
                self.draft = local
                self.receipt = local?.receipt
                self.banner = "详情加载失败（可能离线）：" + error.localizedDescription
            }
        }
    }

    public func scan(_ code: String) {
        guard let pickup = selected else { return }
        Task { [weak self] in
            guard let self else { return }
            let result = await self.drafts.applyScan(pickup: pickup, tubeCode: code)
            let updated = await self.drafts.draft(for: pickup.id)
            self.draft = updated
            switch result.outcome {
            case .added: self.scanMessage = "已记录 " + code
            case .unexpected: self.scanMessage = "异常管 " + code + "：请填写原因"
            case .duplicate: self.scanMessage = "重复管码 " + code + "：已忽略"
            case .readOnly: self.scanMessage = "只读状态，不能扫码"
            case .unknownPickup: self.scanMessage = "尚未选择取样项"
            }
        }
    }

    public func setReason(tubeCode: String, reason: String) {
        guard let pickup = selected else { return }
        draft?.reasons[tubeCode] = reason
        Task { [weak self] in
            await self?.drafts.setReason(pickup: pickup, tubeCode: tubeCode, reason: reason)
        }
    }

    public func updateNote(_ text: String) {
        guard let pickup = selected else { return }
        draft?.note = text
        Task { [weak self] in
            await self?.drafts.setNote(pickupID: pickup.id, note: text)
        }
    }

    public var canSubmit: Bool {
        guard let pickup = selected, let draft else { return false }
        if draft.receipt != nil { return false }
        if pickup.isReadOnly {
            return draft.idempotencyKey != nil && !draft.scanned.isEmpty
        }
        return DraftStore.blockReason(pickup: pickup, draft: draft) == nil
    }

    public func submit() {
        guard let pickup = selected, !isSubmitting else { return }
        isSubmitting = true
        banner = nil
        Task { [weak self] in
            guard let self else { return }
            let outcome = await self.coordinator.submit(pickup: pickup, maxAttempts: 3)
            let updated = await self.drafts.draft(for: pickup.id)
            self.isSubmitting = false
            self.draft = updated
            switch outcome {
            case .created(let receipt), .replayed(let receipt), .already(let receipt):
                self.receipt = receipt
                self.banner = "交接成功：" + receipt.receiptID
            case .blocked(let reason):
                self.banner = "暂不能提交：" + reason
            case .conflict(let current):
                self.selected = current
                self.banner = "服务端已更新（版本 " + String(current.version) + "），草稿已保留"
            case .failed(let message):
                self.banner = "提交未完成：" + message
            }
        }
    }

    public func saveNote() {
        guard let pickup = selected else { return }
        Task { [weak self] in
            guard let self else { return }
            let outcome = await self.coordinator.patchNote(pickupID: pickup.id, pickup: pickup)
            let updated = await self.drafts.draft(for: pickup.id)
            self.draft = updated
            switch outcome {
            case .ok(let fresh):
                self.selected = fresh
                self.banner = "备注已保存（版本 " + String(fresh.version) + "）"
            case .conflict(let current):
                self.selected = current
                let localNote = updated?.note ?? ""
                let serverNote = current.note.isEmpty ? "（空）" : current.note
                self.conflictMessage = "服务端备注：" + serverNote + "；本地草稿：" + localNote
                    + "。已保留本地草稿，可直接再次保存。"
                self.showConflict = true
            case .failed(let message):
                self.banner = "保存失败：" + message
            }
        }
    }
}

import SwiftUI

struct PickupDetailView: View {
    @ObservedObject var model: AppModel
    let pickup: Pickup

    private var current: Pickup {
        if let selected = model.selected, selected.id == pickup.id { return selected }
        return pickup
    }
    private var draft: PickupDraft? { model.draft }
    private var scanned: Set<String> { Set(draft?.scanned ?? []) }

    var body: some View {
        Form {
            Section("取样项") {
                LabeledContent("编号", value: current.id)
                LabeledContent("站点", value: current.siteName)
                LabeledContent("接样员", value: current.techName)
                LabeledContent("申请单", value: current.requesterCode)
                LabeledContent("管数", value: String(current.tubeCount))
                LabeledContent("版本", value: String(current.version))
                if current.isReadOnly {
                    Text("该状态为只读，不能扫码或提交。").foregroundStyle(.orange)
                }
            }
            Section("逐管核验") {
                ForEach(current.tubeCodes, id: \.self) { tube in
                    HStack {
                        Image(systemName: scanned.contains(tube) ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(scanned.contains(tube) ? Color.green : Color.secondary)
                        Text(tube).monospaced()
                        Spacer()
                        if scanned.contains(tube) {
                            Text("已扫").font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
                let exceptions = scanned.subtracting(Set(current.tubeCodes)).sorted()
                ForEach(exceptions, id: \.self) { tube in
                    VStack(alignment: .leading, spacing: 4) {
                        Text("异常管 " + tube).font(.footnote).foregroundStyle(.orange)
                        TextField("原因（必填）", text: Binding(
                            get: { draft?.reasons[tube] ?? "" },
                            set: { model.setReason(tubeCode: tube, reason: $0) }
                        ))
                    }
                }
                if let message = model.scanMessage {
                    Text(message).font(.footnote).foregroundStyle(.secondary)
                }
                Button("扫码 / 手工录入") { model.showScanner = true }
                    .accessibilityIdentifier("scanButton")
            }
            Section("交接备注") {
                TextEditor(text: Binding(
                    get: { draft?.note ?? "" },
                    set: { model.updateNote($0) }
                ))
                .frame(minHeight: 80)
                .accessibilityIdentifier("noteEditor")
                Button("保存备注") { model.saveNote() }
                    .accessibilityIdentifier("saveNoteButton")
            }
            Section {
                Button(model.isSubmitting ? "提交中…" : "提交交接") { model.submit() }
                    .disabled(!model.canSubmit || model.isSubmitting)
                    .accessibilityIdentifier("submitButton")
                if let receipt = model.receipt {
                    Button("查看回执 " + receipt.receiptID) { model.showReceipt = true }
                        .accessibilityIdentifier("receiptButton")
                }
            }
            if let banner = model.banner {
                Section { Text(banner).font(.footnote) }
            }
        }
        .navigationTitle(current.id)
        .task { model.open(pickup) }
        .sheet(isPresented: $model.showScanner) {
            ScanSheet(model: model)
        }
        .sheet(isPresented: $model.showReceipt) {
            if let receipt = model.receipt {
                ReceiptView(receipt: receipt)
            }
        }
        .alert("备注冲突", isPresented: $model.showConflict) {
            Button("知道了", role: .cancel) { }
        } message: {
            Text(model.conflictMessage)
        }
    }
}

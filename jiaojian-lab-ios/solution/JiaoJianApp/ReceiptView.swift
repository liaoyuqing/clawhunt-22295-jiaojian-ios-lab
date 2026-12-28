import SwiftUI

struct ReceiptView: View {
    let receipt: Receipt

    var body: some View {
        NavigationStack {
            Form {
                Section("回执") {
                    LabeledContent("回执号", value: receipt.receiptID)
                    LabeledContent("取样项", value: receipt.pickupID)
                    LabeledContent("时间", value: receipt.acceptedAt)
                    LabeledContent("交接版本", value: String(receipt.pickupVersion))
                }
                Section("管码") {
                    ForEach(receipt.tubeCodes, id: \.self) { tube in
                        Text(tube).monospaced()
                    }
                }
                if !receipt.exceptions.isEmpty {
                    Section("异常管及原因") {
                        ForEach(receipt.exceptions, id: \.tubeCode) { item in
                            VStack(alignment: .leading) {
                                Text(item.tubeCode).monospaced()
                                Text(item.reason).font(.footnote).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
                Section("备注") {
                    Text(receipt.note.isEmpty ? "（空）" : receipt.note)
                }
            }
            .navigationTitle("交接回执")
        }
    }
}

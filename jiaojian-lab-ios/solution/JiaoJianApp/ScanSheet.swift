import SwiftUI

struct ScanSheet: View {
    @ObservedObject var model: AppModel
    @State private var code: String = ""
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                Section("管码（扫码枪或手工录入）") {
                    TextField("例如 TG-Q-001-A", text: $code)
                        .textInputAutocapitalization(.characters)
                        .autocorrectionDisabled()
                        .accessibilityIdentifier("scanField")
                    Button("确认") {
                        let value = code.trimmingCharacters(in: .whitespacesAndNewlines)
                        guard !value.isEmpty else { return }
                        model.scan(value)
                        code = ""
                    }
                    .accessibilityIdentifier("scanConfirmButton")
                }
                if let message = model.scanMessage {
                    Section { Text(message) }
                }
            }
            .navigationTitle("扫码 / 手工录入")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("完成") { dismiss() }
                }
            }
        }
    }
}

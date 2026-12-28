import SwiftUI

@main
@MainActor
struct JiaoJianLabApp: App {
    @StateObject private var model: AppModel

    init() {
        let environment = ProcessInfo.processInfo.environment
        let rawBase = environment["JIAOJIAN_BASE_URL"] ?? "http://127.0.0.1:8137"
        let baseURL = URL(string: rawBase) ?? URL(string: "http://127.0.0.1:8137")!
        let bootstrap = environment["JIAOJIAN_BOOTSTRAP"] ?? "REF-13282-BOOT"
        _model = StateObject(wrappedValue: AppModel(baseURL: baseURL, bootstrapRefreshCode: bootstrap))
    }

    var body: some Scene {
        WindowGroup {
            ContentView(model: model)
        }
    }
}

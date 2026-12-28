import XCTest

/// Black-box XCUITest coverage of the public SwiftUI flow against the loopback
/// mock. Controls are located only through the accessibility identifiers that
/// brief/task.md tells the learner to keep. No private app type is referenced.
/// Run through scripts/verify.sh on macOS (mock listening on the loopback port).
final class JiaoJianUITests: XCTestCase {
    var app: XCUIApplication!
    let baseURL = URL(string: ProcessInfo.processInfo.environment["JIAOJIAN_BASE_URL"] ?? "http://127.0.0.1:8137")!

    override func setUpWithError() throws {
        continueAfterFailure = false
        app = XCUIApplication()
        app.launchEnvironment["JIAOJIAN_BASE_URL"] = baseURL.absoluteString
        app.launchEnvironment["JIAOJIAN_BOOTSTRAP"] = "REF-13282-BOOT"
    }

    // MARK: - admin helpers

    func admin(_ method: String, _ path: String, body: [String: Any]? = nil) throws -> [String: Any] {
        var request = URLRequest(url: URL(string: path, relativeTo: baseURL)!)
        request.httpMethod = method
        if let body {
            request.httpBody = try JSONSerialization.data(withJSONObject: body)
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        let semaphore = DispatchSemaphore(value: 0)
        var result: [String: Any] = [:]
        var capturedError: Error?
        URLSession.shared.dataTask(with: request) { data, _, error in
            capturedError = error
            if let data, let object = try? JSONSerialization.jsonObject(with: data) {
                result = object as? [String: Any] ?? [:]
            }
            semaphore.signal()
        }.resume()
        _ = semaphore.wait(timeout: .now() + 15)
        if let capturedError { throw capturedError }
        return result
    }

    func resetServer() throws {
        _ = try admin("POST", "/_admin/reset", body: ["token_ttl_ms": 60000])
    }

    func firstPendingPickup(minTubes: Int) throws -> (id: String, tubes: [String]) {
        let state = try admin("GET", "/_admin/state")
        let pickups = state["pickups"] as? [[String: Any]] ?? []
        for pickup in pickups {
            let status = pickup["status"] as? String ?? ""
            let tubes = pickup["tube_codes"] as? [String] ?? []
            if (status == "pending" || status == "collected") && tubes.count >= minTubes {
                return (pickup["id"] as! String, tubes.sorted())
            }
        }
        XCTFail("no pending pickup in seed")
        return ("PK-0001", [])
    }

    func logEntries() throws -> [[String: Any]] {
        let envelope = try admin("GET", "/_admin/log")
        return envelope["entries"] as? [[String: Any]] ?? []
    }

    // MARK: - UI helpers

    func waitForList() {
        XCTAssertTrue(app.navigationBars["交签 · 待交接"].waitForExistence(timeout: 20))
    }

    func openPickup(_ id: String) {
        let row = app.buttons["pickupRow-" + id]
        XCTAssertTrue(row.waitForExistence(timeout: 20), "row " + id + " not visible")
        row.tap()
        XCTAssertTrue(app.buttons["scanButton"].waitForExistence(timeout: 10))
    }

    func scan(_ tube: String) {
        app.buttons["scanButton"].tap()
        let field = app.textFields["scanField"]
        XCTAssertTrue(field.waitForExistence(timeout: 5))
        field.tap()
        field.typeText(tube)
        app.buttons["scanConfirmButton"].tap()
        app.buttons["完成"].firstMatch.tap()
    }

    func scanAll(_ tubes: [String]) {
        for tube in tubes { scan(tube) }
    }

    func submitAndWaitForReceipt() {
        let submit = app.buttons["submitButton"]
        XCTAssertTrue(submit.waitForExistence(timeout: 5))
        XCTAssertTrue(submit.isEnabled, "submit should be enabled")
        submit.tap()
        XCTAssertTrue(app.buttons["receiptButton"].waitForExistence(timeout: 25), "receipt button did not appear")
    }

    // MARK: - r1

    func testListShowsServerRowsAndSearchFilters() throws {
        try resetServer()
        app.launch()
        waitForList()
        XCTAssertTrue(app.buttons["pickupRow-PK-0001"].waitForExistence(timeout: 20))
        app.searchFields.firstMatch.tap()
        app.searchFields.firstMatch.typeText("PK-0050")
        XCTAssertTrue(app.buttons["pickupRow-PK-0050"].waitForExistence(timeout: 20))
        XCTAssertFalse(app.buttons["pickupRow-PK-0001"].exists)
    }

    func testRefreshRecoversFromExpiredTokenAndUses304() throws {
        try resetServer()
        app.launch()
        waitForList()
        XCTAssertTrue(app.buttons["pickupRow-PK-0001"].waitForExistence(timeout: 20))
        _ = try admin("POST", "/_admin/expire", body: [:])
        app.buttons["刷新"].tap()
        XCTAssertTrue(app.buttons["pickupRow-PK-0001"].waitForExistence(timeout: 20))
        Thread.sleep(forTimeInterval: 0.5)
        app.buttons["刷新"].tap()
        Thread.sleep(forTimeInterval: 1.0)
        let notModified = try logEntries().filter { ($0["status"] as? Int) == 304 }
        XCTAssertFalse(notModified.isEmpty, "second refresh should revalidate with ETag and get 304")
    }

    func testServerSideChangeIsVisible() throws {
        try resetServer()
        _ = try admin("POST", "/_admin/state", body: ["add_pickup": ["id": "PK-9001", "site_id": "SITE-W",
                                                          "site_name": "梧里社区采样点", "tube_codes": ["TG-W-901-A"],
                                                          "tube_count": 1, "status": "pending"]])
        app.launch()
        waitForList()
        app.searchFields.firstMatch.tap()
        app.searchFields.firstMatch.typeText("PK-9001")
        XCTAssertTrue(app.buttons["pickupRow-PK-9001"].waitForExistence(timeout: 20))
    }

    func testUnknownStatusIsReadOnly() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 1)
        _ = try admin("POST", "/_admin/state", body: ["set_status": ["id": pickup.id, "status": "hold_v2"]])
        app.launch()
        waitForList()
        app.searchFields.firstMatch.tap()
        app.searchFields.firstMatch.typeText(pickup.id)
        XCTAssertTrue(app.buttons["pickupRow-" + pickup.id].waitForExistence(timeout: 20))
        openPickup(pickup.id)
        XCTAssertTrue(app.staticTexts["该状态为只读，不能扫码或提交。"].waitForExistence(timeout: 10))
        let submit = app.buttons["submitButton"]
        XCTAssertTrue(submit.waitForExistence(timeout: 5))
        XCTAssertFalse(submit.isEnabled)
    }

    // MARK: - r2

    func testMissingTubeKeepsSubmitDisabledThenReceiptAppears() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 2)
        app.launch()
        waitForList()
        openPickup(pickup.id)
        let submit = app.buttons["submitButton"]
        XCTAssertTrue(submit.waitForExistence(timeout: 10))
        XCTAssertFalse(submit.isEnabled)
        scanAll(pickup.tubes)
        submitAndWaitForReceipt()
        app.buttons["receiptButton"].tap()
        XCTAssertTrue(app.navigationBars["交接回执"].waitForExistence(timeout: 10))
        let posts = try logEntries().filter {
            ($0["method"] as? String) == "POST" && ($0["path"] as? String) == "/v1/handovers"
        }
        XCTAssertEqual(posts.count, 1)
        let state = try admin("GET", "/_admin/state")
        let receipts = state["receipts"] as? [[String: Any]] ?? []
        XCTAssertEqual(receipts.filter { ($0["pickup_id"] as? String) == pickup.id }.count, 1)
    }

    func testIdempotentRetryAfterDroppedResponse() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 1)
        app.launch()
        waitForList()
        openPickup(pickup.id)
        scanAll(pickup.tubes)
        _ = try admin("POST", "/_admin/faults", body: ["rules": [
            ["action": "drop_response", "method": "POST", "path": "/v1/handovers", "times": 1],
        ]])
        submitAndWaitForReceipt()
        let posts = try logEntries().filter {
            ($0["method"] as? String) == "POST" && ($0["path"] as? String) == "/v1/handovers"
        }
        XCTAssertEqual(posts.count, 2)
        let keys = Set(posts.compactMap { ($0["request_headers"] as? [String: Any])?["idempotency_key"] as? String })
        XCTAssertEqual(keys.count, 1)
        let state = try admin("GET", "/_admin/state")
        let receipts = state["receipts"] as? [[String: Any]] ?? []
        XCTAssertEqual(receipts.filter { ($0["pickup_id"] as? String) == pickup.id }.count, 1)
    }

    func testRetryAfter429() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 1)
        app.launch()
        waitForList()
        openPickup(pickup.id)
        scanAll(pickup.tubes)
        _ = try admin("POST", "/_admin/faults", body: ["rules": [
            ["action": "status", "method": "POST", "path": "/v1/handovers", "status": 429, "retry_after": 1, "times": 1],
        ]])
        let started = Date()
        submitAndWaitForReceipt()
        XCTAssertGreaterThanOrEqual(Date().timeIntervalSince(started), 0.95)
        let statuses = try logEntries().filter {
            ($0["method"] as? String) == "POST" && ($0["path"] as? String) == "/v1/handovers"
        }.compactMap { $0["status"] as? Int }
        XCTAssertEqual(statuses.prefix(2).map { $0 }, [429, 201])
    }

    // MARK: - r3

    func testNoteConflictKeepsLocalDraftAndAllowsRetry() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 1)
        app.launch()
        waitForList()
        openPickup(pickup.id)
        let editor = app.textViews["noteEditor"]
        XCTAssertTrue(editor.waitForExistence(timeout: 10))
        editor.tap()
        editor.typeText("本地草稿保留测试")
        _ = try admin("POST", "/_admin/state", body: ["bump_version": [pickup.id]])
        app.buttons["saveNoteButton"].tap()
        let alert = app.alerts["备注冲突"]
        XCTAssertTrue(alert.waitForExistence(timeout: 10))
        alert.buttons["知道了"].tap()
        XCTAssertEqual(editor.value as? String, "本地草稿保留测试")
        app.buttons["saveNoteButton"].tap()
        XCTAssertFalse(app.alerts["备注冲突"].waitForExistence(timeout: 2))
    }

    func testRelaunchRestoresDraftAndReusesKey() throws {
        try resetServer()
        let pickup = try firstPendingPickup(minTubes: 2)
        app.launch()
        waitForList()
        openPickup(pickup.id)
        scan(pickup.tubes[0])
        XCTAssertTrue(app.buttons["submitButton"].isEnabled == false)
        app.terminate()
        app.launch()
        waitForList()
        openPickup(pickup.id)
        XCTAssertTrue(app.staticTexts["已扫"].waitForExistence(timeout: 10), "scanned tube should be restored after relaunch")
        XCTAssertFalse(app.buttons["submitButton"].isEnabled)
        _ = try admin("POST", "/_admin/faults", body: ["rules": [
            ["action": "drop_response", "method": "POST", "path": "/v1/handovers", "times": 1],
        ]])
        scanAll(Array(pickup.tubes.dropFirst()))
        submitAndWaitForReceipt()
        app.terminate()
        app.launch()
        waitForList()
        openPickup(pickup.id)
        XCTAssertTrue(app.staticTexts["已扫"].waitForExistence(timeout: 10))
        let state = try admin("GET", "/_admin/state")
        let receipts = state["receipts"] as? [[String: Any]] ?? []
        XCTAssertEqual(receipts.filter { ($0["pickup_id"] as? String) == pickup.id }.count, 1)
    }
}

import XCTest
import Foundation

/// Unit-test target (hosted by the app) verifies the MOCK API CONTRACT through
/// Foundation only. It deliberately imports no app internals and names no
/// solution type, so any correct Swift implementation passes it. The learner
/// app itself is graded black-box by JiaoJianUITests through the documented
/// accessibility identifiers.
final class JiaoJianKitTests: XCTestCase {

    struct Resp {
        let status: Int
        let data: Data
        let headers: [String: String]
        let error: Error?
    }

    let baseURL: URL = {
        let raw = ProcessInfo.processInfo.environment["JIAOJIAN_BASE_URL"] ?? "http://127.0.0.1:8137"
        return URL(string: raw) ?? URL(string: "http://127.0.0.1:8137")!
    }()

    func url(_ path: String) -> URL {
        URL(string: path, relativeTo: baseURL) ?? baseURL
    }

    func send(_ method: String, _ path: String, headers: [String: String] = [:], json: Any? = nil) async -> Resp {
        var request = URLRequest(url: url(path))
        request.httpMethod = method
        request.timeoutInterval = 20
        for (key, value) in headers { request.setValue(value, forHTTPHeaderField: key) }
        if let json {
            request.httpBody = try? JSONSerialization.data(withJSONObject: json)
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        do {
            let (data, response) = try await URLSession.shared.data(for: request)
            var normalized: [String: String] = [:]
            if let http = response as? HTTPURLResponse {
                for (key, value) in http.allHeaderFields {
                    if let name = key as? String, let text = value as? String { normalized[name.lowercased()] = text }
                }
                return Resp(status: http.statusCode, data: data, headers: normalized, error: nil)
            }
            return Resp(status: -1, data: data, headers: normalized, error: nil)
        } catch {
            return Resp(status: -1, data: Data(), headers: [:], error: error)
        }
    }

    func decode(_ data: Data) throws -> [String: Any] {
        (try JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:]
    }

    @discardableResult
    func admin(_ method: String, _ path: String, json: Any? = nil) async throws -> [String: Any] {
        let response = await send(method, path, json: json)
        XCTAssertEqual(response.status, 200, "admin " + path + " failed")
        return try decode(response.data)
    }

    func resetServer() async throws {
        _ = try await admin("POST", "/_admin/reset", json: ["token_ttl_ms": 60000])
    }

    func refresh(code: String = "REF-13282-BOOT") async throws -> [String: Any] {
        let response = await send("POST", "/v1/session/refresh", json: ["refresh_code": code])
        XCTAssertEqual(response.status, 200, "refresh failed")
        return try decode(response.data)
    }

    func testMockAuthPaginationAndETag() async throws {
        try await resetServer()
        let anonymous = await send("GET", "/v1/pickups")
        XCTAssertEqual(anonymous.status, 401)
        let session = try await refresh()
        let token = session["token"] as! String
        let auth = ["Authorization": "Bearer " + token]
        var cursor: String? = nil
        var ids: [String] = []
        var pages = 0
        var firstPageStatus = 0
        var conditionalStatus = 0
        var firstETag = ""
        repeat {
            var path = "/v1/pickups?limit=7"
            if let cursor {
                let encoded = cursor.addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? cursor
                path += "&cursor=" + encoded
            }
            let response = await send("GET", path, headers: auth)
            if pages == 0 {
                firstPageStatus = response.status
                firstETag = response.headers["etag"] ?? ""
                var conditionalHeaders = auth
                conditionalHeaders["If-None-Match"] = firstETag
                let conditional = await send("GET", path, headers: conditionalHeaders)
                conditionalStatus = conditional.status
            }
            XCTAssertEqual(response.status, 200)
            let object = try decode(response.data)
            let items = object["items"] as? [[String: Any]] ?? []
            ids.append(contentsOf: items.compactMap { $0["id"] as? String })
            cursor = object["next_cursor"] as? String
            pages += 1
        } while cursor != nil
        XCTAssertEqual(firstPageStatus, 200)
        XCTAssertFalse(firstETag.isEmpty)
        XCTAssertEqual(conditionalStatus, 304)
        XCTAssertEqual(ids.count, 64)
        XCTAssertEqual(Set(ids).count, 64)
        XCTAssertGreaterThanOrEqual(pages, 4)
    }

    func testMockIdempotentHandoverSurvivesDroppedResponse() async throws {
        try await resetServer()
        let session = try await refresh()
        let token = session["token"] as! String
        let auth = ["Authorization": "Bearer " + token]
        let state = try await admin("GET", "/_admin/state")
        let pickups = state["pickups"] as? [[String: Any]] ?? []
        let pickup = pickups.first {
            let status = $0["status"] as? String ?? ""
            let tubes = $0["tube_codes"] as? [String] ?? []
            return (status == "pending" || status == "collected") && !tubes.isEmpty
        }!
        let pickupID = pickup["id"] as! String
        let tubes = (pickup["tube_codes"] as! [String]).sorted()
        let version = pickup["version"] as! Int
        let body: [String: Any] = [
            "pickup_id": pickupID, "tube_codes": tubes, "exceptions": [],
            "note": "unit idempotency", "expected_version": version,
        ]
        _ = try await admin("POST", "/_admin/faults", json: ["rules": [
            ["action": "drop_response", "method": "POST", "path": "/v1/handovers", "times": 1],
        ]])
        let dropped = await send("POST", "/v1/handovers", headers: auth.merging(["Idempotency-Key": "unit-key-1"]) { _, new in new }, json: body)
        XCTAssertEqual(dropped.status, -1)
        XCTAssertNotNil(dropped.error)
        let replay = await send("POST", "/v1/handovers", headers: auth.merging(["Idempotency-Key": "unit-key-1"]) { _, new in new }, json: body)
        XCTAssertEqual(replay.status, 200)
        let replayObject = try decode(replay.data)
        XCTAssertNotNil(replayObject["receipt"])
        var different = body
        different["note"] = "changed payload"
        let conflict = await send("POST", "/v1/handovers", headers: auth.merging(["Idempotency-Key": "unit-key-1"]) { _, new in new }, json: different)
        XCTAssertEqual(conflict.status, 409)
        let secondKey = await send("POST", "/v1/handovers", headers: auth.merging(["Idempotency-Key": "unit-key-2"]) { _, new in new }, json: body)
        XCTAssertEqual(secondKey.status, 409)
        let after = try await admin("GET", "/_admin/state")
        let receipts = after["receipts"] as? [[String: Any]] ?? []
        XCTAssertEqual(receipts.filter { ($0["pickup_id"] as? String) == pickupID }.count, 1)
    }

    func testMockPatch412AndUnknownStatus() async throws {
        try await resetServer()
        let session = try await refresh()
        let token = session["token"] as! String
        let auth = ["Authorization": "Bearer " + token]
        var state = try await admin("GET", "/_admin/state")
        var pickups = state["pickups"] as? [[String: Any]] ?? []
        let pickup = pickups.first { ($0["status"] as? String) == "pending" }!
        let pickupID = pickup["id"] as! String
        let version = pickup["version"] as! Int
        let first = await send("PATCH", "/v1/pickups/" + pickupID,
                               headers: auth.merging(["If-Match": String(format: "\"%d\"", version)]) { _, new in new },
                               json: ["note": "unit note"])
        XCTAssertEqual(first.status, 200)
        _ = try await admin("POST", "/_admin/state", json: ["bump_version": [pickupID]])
        let stale = await send("PATCH", "/v1/pickups/" + pickupID,
                               headers: auth.merging(["If-Match": String(format: "\"%d\"", version + 1)]) { _, new in new },
                               json: ["note": "stale note"])
        XCTAssertEqual(stale.status, 412)
        let staleObject = try decode(stale.data)
        let current = staleObject["current"] as? [String: Any]
        XCTAssertEqual(current?["version"] as? Int, version + 2)
        let retry = await send("PATCH", "/v1/pickups/" + pickupID,
                               headers: auth.merging(["If-Match": String(format: "\"%d\"", version + 2)]) { _, new in new },
                               json: ["note": "fixed note"])
        XCTAssertEqual(retry.status, 200)
        _ = try await admin("POST", "/_admin/state", json: ["set_status": ["id": pickupID, "status": "hold_v2"]])
        state = try await admin("GET", "/_admin/state")
        pickups = state["pickups"] as? [[String: Any]] ?? []
        XCTAssertEqual(pickups.first { ($0["id"] as? String) == pickupID }?["status"] as? String, "hold_v2")
    }

    func testMockRefreshCodeRotation() async throws {
        try await resetServer()
        let first = try await refresh()
        let rotated = first["refresh_code"] as! String
        XCTAssertNotEqual(rotated, "REF-13282-BOOT")
        let reuse = await send("POST", "/v1/session/refresh", json: ["refresh_code": "REF-13282-BOOT"])
        XCTAssertEqual(reuse.status, 401)
        let second = await send("POST", "/v1/session/refresh", json: ["refresh_code": rotated])
        XCTAssertEqual(second.status, 200)
    }
}

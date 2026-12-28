import Foundation

/// Persists the rotated refresh code before the new token is ever used.
public final class RefreshCodeStore: @unchecked Sendable {
    private let fileURL: URL

    public init(fileURL: URL) {
        self.fileURL = fileURL
    }

    public func load() -> String? {
        guard let text = try? String(contentsOf: fileURL, encoding: .utf8) else { return nil }
        let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? nil : trimmed
    }

    public func save(_ code: String) {
        try? FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(),
                                                 withIntermediateDirectories: true)
        if let data = code.data(using: .utf8) {
            try? data.write(to: fileURL, options: .atomic)
        }
    }
}

/// Single-flight access-token actor. One refresh at a time; a waiting caller
/// joins the in-flight task. `rejectedToken` lets a 401 retry reuse a token
/// another caller already refreshed instead of rotating again.
public actor SessionActor {
    private let api: APIClient
    private let codeStore: RefreshCodeStore
    private let bootstrapCode: String
    private var token: String?
    private var expiry: Date = .distantPast
    private var inFlight: Task<String, Error>?

    public init(api: APIClient, refreshCodeStore: RefreshCodeStore, bootstrapRefreshCode: String) {
        self.api = api
        self.codeStore = refreshCodeStore
        self.bootstrapCode = bootstrapRefreshCode
    }

    public func accessToken(rejectedToken: String? = nil) async throws -> String {
        if let token, Date() < expiry.addingTimeInterval(-0.2),
           rejectedToken == nil || token != rejectedToken {
            return token
        }
        if let inFlight {
            return try await inFlight.value
        }
        let task = Task { try await self.performRefresh() }
        inFlight = task
        do {
            let value = try await task.value
            inFlight = nil
            return value
        } catch {
            inFlight = nil
            throw error
        }
    }

    private func performRefresh() async throws -> String {
        let code = codeStore.load() ?? bootstrapCode
        var request = URLRequest(url: api.url("v1/session/refresh"))
        request.httpMethod = "POST"
        request.timeoutInterval = 15
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONEncoder().encode(["refresh_code": code])
        let result = try await api.send(request)
        guard result.status == 200 else {
            let envelope = try? JSONDecoder().decode(ErrorEnvelope.self, from: result.data)
            throw APIError.refreshFailed(result.status, envelope?.error)
        }
        let response = try JSONDecoder().decode(RefreshResponse.self, from: result.data)
        // Persist the rotated refresh code before exposing the new token.
        codeStore.save(response.refreshCode)
        token = response.token
        expiry = Date().addingTimeInterval(Double(response.expiresInMs) / 1000.0)
        return response.token
    }
}

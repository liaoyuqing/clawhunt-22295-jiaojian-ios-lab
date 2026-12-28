import Foundation

public struct HTTPResult: Sendable {
    public let status: Int
    public let data: Data
    public let headers: [String: String]

    public func header(_ name: String) -> String? {
        headers[name.lowercased()]
    }
}

public enum APIError: Error, LocalizedError, Sendable {
    case transport(String)
    case invalidResponse
    case refreshFailed(Int, String?)
    case http(Int, String?)

    public var errorDescription: String? {
        switch self {
        case .transport(let message): return "网络不可用：" + message
        case .invalidResponse: return "无效的服务端响应"
        case .refreshFailed(let status, let code): return "刷新令牌失败（" + String(status) + "）" + (code ?? "")
        case .http(let status, let code): return "接口返回 " + String(status) + (code.map { " " + $0 } ?? "")
        }
    }
}

/// Thin URLSession wrapper. All request building lives here.
public final class APIClient: @unchecked Sendable {
    public let baseURL: URL
    private let session: URLSession

    public init(baseURL: URL, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.session = session
    }

    public func send(_ request: URLRequest) async throws -> HTTPResult {
        do {
            let (data, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else { throw APIError.invalidResponse }
            var headers: [String: String] = [:]
            for (key, value) in http.allHeaderFields {
                if let name = key as? String, let text = value as? String {
                    headers[name.lowercased()] = text
                }
            }
            return HTTPResult(status: http.statusCode, data: data, headers: headers)
        } catch let error as APIError {
            throw error
        } catch {
            throw APIError.transport(error.localizedDescription)
        }
    }

    public func url(_ path: String, query: [String: String] = [:]) -> URL {
        var components = URLComponents(url: baseURL.appendingPathComponent(path), resolvingAgainstBaseURL: false)
        if !query.isEmpty {
            components?.queryItems = query.keys.sorted().map { key in
                URLQueryItem(name: key, value: query[key])
            }
        }
        return components?.url ?? baseURL
    }
}

public enum RetryPolicy {
    /// Seconds to wait from Retry-After, clamped to [0, 30], else fallback.
    public static func seconds(from result: HTTPResult, fallback: Double) -> Double {
        guard let raw = result.header("Retry-After"), let value = Double(raw) else { return fallback }
        return min(max(value, 0), 30)
    }
}

/// Bearer-authenticated request layer with one retry after a token refresh.
public actor AuthorizedClient {
    private let api: APIClient
    private let session: SessionActor

    public init(api: APIClient, session: SessionActor) {
        self.api = api
        self.session = session
    }

    public func send(method: String, url: URL, headers: [String: String] = [:],
                     body: Data? = nil, retryTransient: Bool = true,
                     maxAttempts: Int = 4) async throws -> HTTPResult {
        var token = try await session.accessToken()
        var attempt = 0
        while true {
            attempt += 1
            var request = URLRequest(url: url)
            request.httpMethod = method
            request.timeoutInterval = 15
            request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
            request.setValue("application/json", forHTTPHeaderField: "Accept")
            for (key, value) in headers {
                request.setValue(value, forHTTPHeaderField: key)
            }
            if let body {
                request.httpBody = body
                request.setValue("application/json; charset=utf-8", forHTTPHeaderField: "Content-Type")
            }
            let result = try await api.send(request)
            if result.status == 401, attempt <= maxAttempts {
                if let envelope = try? JSONDecoder().decode(ErrorEnvelope.self, from: result.data),
                   let code = envelope.error, code.hasPrefix("token_") {
                    token = try await session.accessToken(rejectedToken: token)
                    continue
                }
            }
            if retryTransient, result.status == 429 || result.status == 503, attempt < maxAttempts {
                let fallback: Double = result.status == 429 ? 1.0 : 0.25
                let seconds = RetryPolicy.seconds(from: result, fallback: fallback)
                try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
                continue
            }
            return result
        }
    }
}

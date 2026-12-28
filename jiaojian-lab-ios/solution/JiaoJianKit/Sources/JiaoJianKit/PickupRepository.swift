import Foundation

public struct CachedPage: Codable, Sendable {
    public let etag: String?
    public let payload: PickupListResponse
}

/// Disk-backed ETag + body cache keyed by the full request URL.
public final class PageCacheStore: @unchecked Sendable {
    private let fileURL: URL
    private var cache: [String: CachedPage]

    public init(fileURL: URL) {
        self.fileURL = fileURL
        if let data = try? Data(contentsOf: fileURL),
           let decoded = try? JSONDecoder().decode([String: CachedPage].self, from: data) {
            cache = decoded
        } else {
            cache = [:]
        }
    }

    public func page(for url: String) -> CachedPage? {
        cache[url]
    }

    public func store(_ page: CachedPage, for url: String) {
        cache[url] = page
        try? FileManager.default.createDirectory(at: fileURL.deletingLastPathComponent(),
                                                 withIntermediateDirectories: true)
        if let data = try? JSONEncoder().encode(cache) {
            try? data.write(to: fileURL, options: .atomic)
        }
    }
}

/// Owns list state. Generation guard drops late responses from older queries;
/// cursor pagination merges by pickup id; ETag/304 uses the page cache.
public actor PickupRepository {
    private let api: APIClient
    private let authorized: AuthorizedClient
    private let cache: PageCacheStore
    private let decoder = JSONDecoder()
    private var generation = 0
    private var visible: [Pickup] = []

    public init(api: APIClient, authorized: AuthorizedClient, pageCache: PageCacheStore) {
        self.api = api
        self.authorized = authorized
        self.cache = pageCache
    }

    public func list(site: String?, query: String?) async throws -> [Pickup] {
        generation += 1
        let myGeneration = generation
        var merged: [String: Pickup] = [:]
        var cursor: String?
        var pageCount = 0
        repeat {
            var params: [String: String] = [:]
            if let site, !site.isEmpty { params["site"] = site }
            if let query, !query.isEmpty { params["q"] = query }
            if let cursor { params["cursor"] = cursor }
            let url = api.url("v1/pickups", query: params)
            let key = url.absoluteString
            let cached = cache.page(for: key)
            var headers: [String: String] = [:]
            if let etag = cached?.etag { headers["If-None-Match"] = etag }
            let result = try await authorized.send(method: "GET", url: url, headers: headers)
            let payload: PickupListResponse
            if result.status == 304, let cached {
                payload = cached.payload
            } else if result.status == 200 {
                payload = try decoder.decode(PickupListResponse.self, from: result.data)
                cache.store(CachedPage(etag: result.header("ETag"), payload: payload), for: key)
            } else {
                let code = (try? decoder.decode(ErrorEnvelope.self, from: result.data))?.error
                throw APIError.http(result.status, code)
            }
            for item in payload.items {
                merged[item.id] = item
            }
            cursor = payload.nextCursor
            pageCount += 1
            if pageCount > 1000 { break }
        } while cursor != nil
        let rows = merged.values.sorted { $0.id < $1.id }
        if myGeneration == generation {
            visible = rows
        }
        return rows
    }

    public func detail(id: String) async throws -> Pickup {
        let result = try await authorized.send(method: "GET", url: api.url("v1/pickups/" + id))
        guard result.status == 200 else {
            let code = (try? decoder.decode(ErrorEnvelope.self, from: result.data))?.error
            throw APIError.http(result.status, code)
        }
        return try decoder.decode(PickupEnvelope.self, from: result.data).pickup
    }

    public func currentVisible() -> [Pickup] {
        visible
    }
}

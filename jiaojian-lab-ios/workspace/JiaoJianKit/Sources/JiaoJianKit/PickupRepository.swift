import Foundation

struct SeedDocument: Decodable {
    let pickups: [Pickup]
}

enum ProtoError: Error {
    case notFound
}

/// r0 prototype: reads the bundled seeds.json and shows only the first 8 rows.
/// No cursor, no ETag, no server, no generation guard.
actor PickupRepository {
    private let decoder = JSONDecoder()
    private var all: [Pickup] = []

    init() {
        load()
    }

    private func load() {
        if let url = Bundle.main.url(forResource: "seeds", withExtension: "json"),
           let data = try? Data(contentsOf: url),
           let document = try? decoder.decode(SeedDocument.self, from: data) {
            all = document.pickups
        }
    }

    func list(site: String?, query: String?) async throws -> [Pickup] {
        let needle = (query ?? "").lowercased()
        let filtered = all.filter { pickup in
            let siteMatch = site == nil || pickup.siteID == site
            let queryMatch = needle.isEmpty
                || pickup.id.lowercased().contains(needle)
                || pickup.requesterCode.lowercased().contains(needle)
            return siteMatch && queryMatch
        }
        return Array(filtered.prefix(8))
    }

    func detail(id: String) async throws -> Pickup {
        guard let found = all.first(where: { $0.id == id }) else { throw ProtoError.notFound }
        return found
    }

    func currentVisible() -> [Pickup] { all }
}

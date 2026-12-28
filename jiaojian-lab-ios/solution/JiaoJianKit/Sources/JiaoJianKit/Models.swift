import Foundation

// Shared model layer for the JiaoJian lab. All server fields are decoded
// defensively so an unknown status value never breaks the list.

public struct Pickup: Codable, Identifiable, Equatable, Hashable, Sendable {
    public let id: String
    public let siteID: String
    public let siteName: String
    public let techID: String
    public let techName: String
    public let scheduledSlot: String
    public let requesterCode: String
    public let specimenKind: String
    public let tubeCodes: [String]
    public let tubeCount: Int
    public let status: String
    public let version: Int
    public let note: String
    public let updatedAt: String

    public var isOpen: Bool { status == "pending" || status == "collected" }
    public var isReadOnly: Bool { !isOpen }

    enum CodingKeys: String, CodingKey {
        case id
        case siteID = "site_id"
        case siteName = "site_name"
        case techID = "tech_id"
        case techName = "tech_name"
        case scheduledSlot = "scheduled_slot"
        case requesterCode = "requester_code"
        case specimenKind = "specimen_kind"
        case tubeCodes = "tube_codes"
        case tubeCount = "tube_count"
        case status, version, note
        case updatedAt = "updated_at"
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(String.self, forKey: .id)
        siteID = try container.decodeIfPresent(String.self, forKey: .siteID) ?? ""
        siteName = try container.decodeIfPresent(String.self, forKey: .siteName) ?? ""
        techID = try container.decodeIfPresent(String.self, forKey: .techID) ?? ""
        techName = try container.decodeIfPresent(String.self, forKey: .techName) ?? ""
        scheduledSlot = try container.decodeIfPresent(String.self, forKey: .scheduledSlot) ?? ""
        requesterCode = try container.decodeIfPresent(String.self, forKey: .requesterCode) ?? ""
        specimenKind = try container.decodeIfPresent(String.self, forKey: .specimenKind) ?? ""
        tubeCodes = try container.decodeIfPresent([String].self, forKey: .tubeCodes) ?? []
        tubeCount = try container.decodeIfPresent(Int.self, forKey: .tubeCount) ?? tubeCodes.count
        status = try container.decodeIfPresent(String.self, forKey: .status) ?? "unknown"
        version = try container.decodeIfPresent(Int.self, forKey: .version) ?? 0
        note = try container.decodeIfPresent(String.self, forKey: .note) ?? ""
        updatedAt = try container.decodeIfPresent(String.self, forKey: .updatedAt) ?? ""
    }
}

public struct PickupListResponse: Codable, Sendable {
    public let items: [Pickup]
    public let nextCursor: String?
    public let snapshotTotal: Int

    enum CodingKeys: String, CodingKey {
        case items
        case nextCursor = "next_cursor"
        case snapshotTotal = "snapshot_total"
    }
}

public struct HandoverException: Codable, Equatable, Hashable, Sendable {
    public let tubeCode: String
    public let reason: String

    public init(tubeCode: String, reason: String) {
        self.tubeCode = tubeCode
        self.reason = reason
    }

    enum CodingKeys: String, CodingKey {
        case tubeCode = "tube_code"
        case reason
    }
}

public struct Receipt: Codable, Identifiable, Equatable, Sendable {
    public let receiptID: String
    public let pickupID: String
    public let tubeCodes: [String]
    public let exceptions: [HandoverException]
    public let note: String
    public let acceptedAt: String
    public let pickupVersion: Int

    public var id: String { receiptID }

    public init(receiptID: String, pickupID: String, tubeCodes: [String],
                exceptions: [HandoverException], note: String, acceptedAt: String,
                pickupVersion: Int) {
        self.receiptID = receiptID
        self.pickupID = pickupID
        self.tubeCodes = tubeCodes
        self.exceptions = exceptions
        self.note = note
        self.acceptedAt = acceptedAt
        self.pickupVersion = pickupVersion
    }

    enum CodingKeys: String, CodingKey {
        case receiptID = "receipt_id"
        case pickupID = "pickup_id"
        case tubeCodes = "tube_codes"
        case exceptions, note
        case acceptedAt = "accepted_at"
        case pickupVersion = "pickup_version"
    }
}

public struct HandoverRequest: Encodable, Sendable {
    public let pickupID: String
    public let tubeCodes: [String]
    public let exceptions: [HandoverException]
    public let note: String
    public let expectedVersion: Int?

    enum CodingKeys: String, CodingKey {
        case pickupID = "pickup_id"
        case tubeCodes = "tube_codes"
        case exceptions, note
        case expectedVersion = "expected_version"
    }
}

public struct HandoverEnvelope: Decodable, Sendable {
    public let receipt: Receipt
}

public struct PickupEnvelope: Decodable, Sendable {
    public let pickup: Pickup
}

public struct PatchRequest: Encodable, Sendable {
    public let note: String
}

public struct ErrorEnvelope: Decodable, Sendable {
    public let error: String?
    public let message: String?
    public let current: Pickup?
    public let missing: [String]?
    public let unexpected: [String]?
    public let unexplained: [String]?
}

public struct RefreshResponse: Decodable, Sendable {
    public let token: String
    public let refreshCode: String
    public let expiresInMs: Int

    enum CodingKeys: String, CodingKey {
        case token
        case refreshCode = "refresh_code"
        case expiresInMs = "expires_in_ms"
    }
}

// MARK: - Draft layer

public struct PickupDraft: Codable, Equatable, Sendable {
    public var scanned: [String]
    public var reasons: [String: String]
    public var note: String
    public var idempotencyKey: String?
    public var expectedVersion: Int?
    public var baseVersion: Int
    public var receipt: Receipt?

    public init(scanned: [String], reasons: [String: String], note: String,
                idempotencyKey: String?, expectedVersion: Int?, baseVersion: Int,
                receipt: Receipt?) {
        self.scanned = scanned
        self.reasons = reasons
        self.note = note
        self.idempotencyKey = idempotencyKey
        self.expectedVersion = expectedVersion
        self.baseVersion = baseVersion
        self.receipt = receipt
    }

    public static func fresh(for pickup: Pickup) -> PickupDraft {
        PickupDraft(scanned: [], reasons: [:], note: pickup.note, idempotencyKey: nil,
                    expectedVersion: pickup.version, baseVersion: pickup.version, receipt: nil)
    }
}

public enum ScanOutcome: String, Sendable {
    case added, duplicate, unexpected, readOnly = "read_only", unknownPickup = "unknown_pickup"
}

public struct ScanResult: Sendable {
    public let accepted: Bool
    public let outcome: ScanOutcome

    public init(accepted: Bool, outcome: ScanOutcome) {
        self.accepted = accepted
        self.outcome = outcome
    }
}

public enum SubmitOutcome: Sendable {
    case created(Receipt)
    case replayed(Receipt)
    case already(Receipt)
    case blocked(String)
    case conflict(Pickup)
    case failed(message: String)
}

public enum PatchOutcome: Sendable {
    case ok(Pickup)
    case conflict(Pickup)
    case failed(message: String)
}

import Foundation

nonisolated enum LifelineEndpoints {
    private static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        return encoder
    }()

    static func healthz() -> Endpoint {
        Endpoint(path: "/healthz", method: .get, requiresAuth: false)
    }

    static func googleAuth(_ dto: GoogleAuthRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/auth/google",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: false
        )
    }

    static func devAuth(_ dto: DevAuthRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/auth/dev",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: false
        )
    }

    static func me() -> Endpoint {
        Endpoint(path: "/v1/me", method: .get, requiresAuth: true)
    }

    static func phoneVerifyStart(_ dto: PhoneVerifyStartRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/phone/verify/start",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func phoneVerifyCheck(_ dto: PhoneVerifyCheckRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/phone/verify/check",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func personas() -> Endpoint {
        Endpoint(path: "/v1/personas", method: .get, requiresAuth: true)
    }

    static func scenarios() -> Endpoint {
        Endpoint(path: "/v1/scenarios", method: .get, requiresAuth: true)
    }

    static func createEscapeCall(_ dto: CreateEscapeCallRequestDTO, idempotencyKey: String) throws -> Endpoint {
        Endpoint(
            path: "/v1/calls/escape",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true,
            idempotencyKey: idempotencyKey
        )
    }

    static func cancelCall(callId: String) -> Endpoint {
        Endpoint(
            path: "/v1/calls/\(callId)/cancel",
            method: .post,
            requiresAuth: true
        )
    }

    static func calls() -> Endpoint {
        Endpoint(path: "/v1/calls", method: .get, requiresAuth: true)
    }

    static func callDetail(callId: String) -> Endpoint {
        Endpoint(path: "/v1/calls/\(callId)", method: .get, requiresAuth: true)
    }

    static func callTranscript(callId: String) -> Endpoint {
        Endpoint(path: "/v1/calls/\(callId)/transcript", method: .get, requiresAuth: true)
    }

    static func callEvents(callId: String) -> Endpoint {
        Endpoint(path: "/v1/calls/\(callId)/events", method: .get, requiresAuth: true)
    }

    static func updateConsent(_ dto: UpdateConsentRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/me/consents",
            method: .put,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func deleteAccount() -> Endpoint {
        Endpoint(path: "/v1/me", method: .delete, requiresAuth: true)
    }

    static func latencyInsights() -> Endpoint {
        Endpoint(path: "/v1/insights/latency", method: .get, requiresAuth: true)
    }

    // MARK: - Backrooms Workflow Endpoints

    static func updateTargetPhone(_ dto: DirectPhoneUpdateRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/me/phone",
            method: .put,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func callers() -> Endpoint {
        Endpoint(path: "/v1/callers", method: .get, requiresAuth: true)
    }

    static func createCaller(_ dto: CallerPersonaUpsertRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/callers",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func updateCaller(id: String, _ dto: CallerPersonaUpsertRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/callers/\(id)",
            method: .put,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func deleteCaller(id: String) -> Endpoint {
        Endpoint(
            path: "/v1/callers/\(id)",
            method: .delete,
            requiresAuth: true
        )
    }

    static func previewVoice(_ dto: VoicePreviewRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/voices/preview",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true,
            acceptHeader: "audio/wav, */*"
        )
    }

    static func suggestMotivation(_ dto: MotivationSuggestRequestDTO) throws -> Endpoint {
        Endpoint(
            path: "/v1/callers/suggest-motivation",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true
        )
    }

    static func createBackroomsCall(_ dto: BackroomsCallCreateRequestDTO, idempotencyKey: String) throws -> Endpoint {
        Endpoint(
            path: "/v1/calls/backrooms",
            method: .post,
            body: try encoder.encode(dto),
            requiresAuth: true,
            idempotencyKey: idempotencyKey
        )
    }
}

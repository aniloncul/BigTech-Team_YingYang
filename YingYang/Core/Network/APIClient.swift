import Foundation

nonisolated protocol APIClientProtocol: Sendable {
    func request<Response: Decodable & Sendable>(
        _ endpoint: Endpoint,
        responseType: Response.Type
    ) async throws -> Response

    func requestVoid(_ endpoint: Endpoint) async throws
    func requestData(_ endpoint: Endpoint) async throws -> Data
    func currentBaseURL() async -> URL
    func updateBaseURL(_ url: URL) async
}

actor DefaultAPIClient: APIClientProtocol {
    private var baseURL: URL
    private let session: URLSession
    private let keychain: any KeychainStoreProtocol
    private let logger: LoggerService
    private let decoder: JSONDecoder
    private var refreshTask: Task<String, Error>?

    init(
        baseURL: URL,
        session: URLSession = .shared,
        keychain: any KeychainStoreProtocol,
        logger: LoggerService
    ) {
        self.baseURL = baseURL
        self.session = session
        self.keychain = keychain
        self.logger = logger

        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let container = try decoder.singleValueContainer()
            let raw = try container.decode(String.self).trimmingCharacters(in: .whitespacesAndNewlines)
            if let date = Self.parseISO8601Date(raw) {
                return date
            }
            throw DecodingError.dataCorruptedError(
                in: container,
                debugDescription: "Invalid ISO8601 date: \(raw)"
            )
        }
        self.decoder = decoder
    }

    private static func parseISO8601Date(_ raw: String) -> Date? {
        let normalized = raw.contains(" ") && !raw.contains("T")
            ? raw.replacingOccurrences(of: " ", with: "T")
            : raw
        let hasTimezone = normalized.hasSuffix("Z")
            || normalized.hasSuffix("z")
            || normalized.range(of: #"[+-]\d{2}:?\d{2}$"#, options: .regularExpression) != nil
        let candidate = hasTimezone ? normalized : "\(normalized)Z"

        let isoFractional = ISO8601DateFormatter()
        isoFractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = isoFractional.date(from: candidate) {
            return date
        }
        let isoStandard = ISO8601DateFormatter()
        isoStandard.formatOptions = [.withInternetDateTime]
        return isoStandard.date(from: candidate)
    }

    func currentBaseURL() -> URL {
        baseURL
    }

    func updateBaseURL(_ url: URL) {
        self.baseURL = url
    }

    func request<Response: Decodable & Sendable>(
        _ endpoint: Endpoint,
        responseType: Response.Type
    ) async throws -> Response {
        let data = try await executeWithRetry(endpoint: endpoint, allowRefresh: endpoint.requiresAuth)
        do {
            return try decoder.decode(Response.self, from: data)
        } catch {
            logger.error("Decoding error for \(endpoint.path): \(error.localizedDescription)")
            throw NetworkError.decodingFailed(error.localizedDescription)
        }
    }

    func requestVoid(_ endpoint: Endpoint) async throws {
        _ = try await executeWithRetry(endpoint: endpoint, allowRefresh: endpoint.requiresAuth)
    }

    func requestData(_ endpoint: Endpoint) async throws -> Data {
        try await executeWithRetry(endpoint: endpoint, allowRefresh: endpoint.requiresAuth)
    }

    private func executeWithRetry(endpoint: Endpoint, allowRefresh: Bool) async throws -> Data {
        let token = endpoint.requiresAuth ? keychain.readAccessToken() : nil
        let request = try endpoint.buildURLRequest(baseURL: baseURL, accessToken: token)

        let (data, httpResponse) = try await performDataTask(request)

        if httpResponse.statusCode == 401 && allowRefresh {
            let refreshedAccessToken = try await singleFlightRefresh()
            let retryRequest = try endpoint.buildURLRequest(baseURL: baseURL, accessToken: refreshedAccessToken)
            let (retryData, retryResponse) = try await performDataTask(retryRequest)
            return try validateHTTPResponse(retryResponse, data: retryData)
        }

        return try validateHTTPResponse(httpResponse, data: data)
    }

    private func performDataTask(_ request: URLRequest) async throws -> (Data, HTTPURLResponse) {
        do {
            let (data, response) = try await session.data(for: request)
            guard let httpResponse = response as? HTTPURLResponse else {
                throw NetworkError.transport("Invalid HTTP response")
            }
            return (data, httpResponse)
        } catch let error as NetworkError {
            throw error
        } catch is CancellationError {
            throw NetworkError.cancelled
        } catch {
            throw NetworkError.transport(error.localizedDescription)
        }
    }

    private func validateHTTPResponse(_ response: HTTPURLResponse, data: Data) throws -> Data {
        switch response.statusCode {
        case 200...299:
            return data
        case 401:
            throw NetworkError.unauthorized
        default:
            let message = extractErrorMessage(from: data)
            throw NetworkError.httpStatus(response.statusCode, message)
        }
    }

    private func extractErrorMessage(from data: Data) -> String? {
        guard !data.isEmpty,
              let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
            return String(data: data, encoding: .utf8)
        }
        if let detail = json["detail"] as? String {
            return detail
        }
        if let message = json["message"] as? String {
            return message
        }
        return nil
    }

    private func singleFlightRefresh() async throws -> String {
        if let existingTask = refreshTask {
            return try await existingTask.value
        }

        let task = Task<String, Error> { [keychain, baseURL, session, decoder] in
            guard let refreshToken = keychain.readRefreshToken(), !refreshToken.isEmpty else {
                throw NetworkError.unauthorized
            }
            let payload = try JSONEncoder().encode(["refresh_token": refreshToken])
            let refreshEndpoint = Endpoint(
                path: "/v1/auth/refresh",
                method: .post,
                body: payload,
                requiresAuth: false
            )
            let request = try refreshEndpoint.buildURLRequest(baseURL: baseURL, accessToken: nil)
            let (data, response) = try await session.data(for: request)
            guard let httpResponse = response as? HTTPURLResponse, (200...299).contains(httpResponse.statusCode) else {
                keychain.clearTokens()
                throw NetworkError.unauthorized
            }

            struct RefreshPayload: Decodable {
                let accessToken: String
                let refreshToken: String

                enum CodingKeys: String, CodingKey {
                    case accessToken = "access_token"
                    case refreshToken = "refresh_token"
                }
            }

            let decoded = try decoder.decode(RefreshPayload.self, from: data)
            keychain.saveAccessToken(decoded.accessToken)
            keychain.saveRefreshToken(decoded.refreshToken)
            return decoded.accessToken
        }

        refreshTask = task
        defer { refreshTask = nil }
        return try await task.value
    }
}

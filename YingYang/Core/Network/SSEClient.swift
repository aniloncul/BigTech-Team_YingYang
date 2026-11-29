import Foundation

nonisolated protocol SSEClientProtocol: Sendable {
    func stream<EventDTO: Decodable & Sendable>(
        endpoint: Endpoint,
        baseURL: URL,
        eventType: EventDTO.Type
    ) -> AsyncThrowingStream<EventDTO, Error>
}

nonisolated final class SSEClient: SSEClientProtocol, Sendable {
    private let session: URLSession
    private let keychain: any KeychainStoreProtocol
    private let logger: LoggerService

    init(
        session: URLSession = .shared,
        keychain: any KeychainStoreProtocol,
        logger: LoggerService
    ) {
        self.session = session
        self.keychain = keychain
        self.logger = logger
    }

    func stream<EventDTO: Decodable & Sendable>(
        endpoint: Endpoint,
        baseURL: URL,
        eventType: EventDTO.Type
    ) -> AsyncThrowingStream<EventDTO, Error> {
        AsyncThrowingStream { continuation in
            let task = Task {
                do {
                    let token = endpoint.requiresAuth ? keychain.readAccessToken() : nil
                    var request = try endpoint.buildURLRequest(baseURL: baseURL, accessToken: token)
                    request.setValue("text/event-stream", forHTTPHeaderField: "Accept")
                    request.timeoutInterval = 180

                    let (bytes, response) = try await session.bytes(for: request)
                    guard let httpResponse = response as? HTTPURLResponse else {
                        throw NetworkError.transport("Invalid SSE HTTP response")
                    }
                    guard (200...299).contains(httpResponse.statusCode) else {
                        if httpResponse.statusCode == 401 {
                            throw NetworkError.unauthorized
                        }
                        throw NetworkError.httpStatus(httpResponse.statusCode, "SSE stream failed")
                    }

                    let decoder = Self.makeDecoder()
                    var dataLines: [String] = []

                    for try await line in bytes.lines {
                        if Task.isCancelled {
                            break
                        }
                        if line.isEmpty {
                            if !dataLines.isEmpty {
                                let payload = dataLines.joined(separator: "\n")
                                dataLines.removeAll(keepingCapacity: true)
                                if let jsonData = payload.data(using: .utf8) {
                                    do {
                                        let decoded = try decoder.decode(EventDTO.self, from: jsonData)
                                        continuation.yield(decoded)
                                    } catch {
                                        logger.error("SSE event decode error: \(error.localizedDescription)")
                                    }
                                }
                            }
                            continue
                        }
                        if line.hasPrefix(":") {
                            continue
                        }
                        if line.hasPrefix("data:") {
                            let content = String(line.dropFirst(5)).trimmingCharacters(in: .whitespaces)
                            dataLines.append(content)
                        }
                    }

                    if !dataLines.isEmpty {
                        let payload = dataLines.joined(separator: "\n")
                        if let jsonData = payload.data(using: .utf8),
                           let decoded = try? decoder.decode(EventDTO.self, from: jsonData) {
                            continuation.yield(decoded)
                        }
                    }
                    continuation.finish()
                } catch is CancellationError {
                    continuation.finish()
                } catch {
                    continuation.finish(throwing: error)
                }
            }

            continuation.onTermination = { _ in
                task.cancel()
            }
        }
    }

    private static func makeDecoder() -> JSONDecoder {
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .custom { decoder in
            let container = try decoder.singleValueContainer()
            let raw = try container.decode(String.self).trimmingCharacters(in: .whitespacesAndNewlines)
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
            if let date = isoStandard.date(from: candidate) {
                return date
            }
            throw DecodingError.dataCorruptedError(
                in: container,
                debugDescription: "Invalid ISO8601 date: \(raw)"
            )
        }
        return decoder
    }
}

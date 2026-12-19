import AuthenticationServices
import Network
import UIKit

// Synthetic HTTP redirect only. Never accept an OAuth code or credentials here.
@MainActor
final class CallbackProbe: NSObject, ObservableObject, ASWebAuthenticationPresentationContextProviding {
    @Published var busy = false
    @Published var status = "검사 전"
    private var listener: NWListener?
    private var session: ASWebAuthenticationSession?
    private var pending = [NWConnection]()
    private var attempt = UUID()
    private var redirected = false

    private var window: UIWindow?

    func presentationAnchor(for session: ASWebAuthenticationSession) -> ASPresentationAnchor {
        window ?? UIWindow()
    }

    func start() {
        guard !busy else { return }
        guard let anchor = UIApplication.shared.connectedScenes.compactMap({ ($0 as? UIWindowScene)?.keyWindow }).first else {
            status = "앱 화면을 다시 열어 주세요."
            return
        }
        window = anchor
        busy = true
        status = "기기 내부 연결을 확인하고 있습니다."
        attempt = UUID()
        let id = attempt
        redirected = false
        do {
            let config = NWParameters.tcp
            config.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
            let socket = try NWListener(using: config)
            listener = socket
            socket.stateUpdateHandler = { [weak self] state in
                Task { @MainActor in
                    guard let self, self.attempt == id, self.busy else { return }
                    switch state {
                    case .ready:
                        guard let port = self.listener?.port else { self.finish("포트 확인 실패"); return }
                        self.open(port: port, id: id)
                    case .failed: self.finish("내부 연결 실패")
                    default: break
                    }
                }
            }
            socket.newConnectionHandler = { [weak self] connection in
                Task { @MainActor in
                    guard let self, self.busy, self.attempt == id, self.pending.count < 8 else {
                        connection.cancel()
                        return
                    }
                    self.pending.append(connection)
                    connection.start(queue: .main)
                    self.receive(connection, id: id, buffer: Data())
                }
            }
            socket.start(queue: .main)
            Task {
                try? await Task.sleep(for: .seconds(60))
                if busy && attempt == id { finish("시간 초과") }
            }
        } catch { finish("검사 시작 실패") }
    }

    private func open(port: NWEndpoint.Port, id: UUID) {
        let url = URL(string: "http://127.0.0.1:\(port.rawValue)/probe/\(id)")!
        // Completion is driven by the one-shot listener, not a custom URL scheme.
        let web = ASWebAuthenticationSession(url: url, callbackURLScheme: nil) { [weak self] _, _ in
            Task { @MainActor in
                if let self, self.attempt == id, self.busy { self.finish("브라우저 닫힘") }
            }
        }
        web.presentationContextProvider = self
        web.prefersEphemeralWebBrowserSession = true
        session = web
        if !web.start() { finish("시스템 브라우저 시작 실패") }
    }

    private func receive(_ connection: NWConnection, id: UUID, buffer: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 8192) { [weak self] chunk, _, done, error in
            Task { @MainActor in
                guard let self, self.busy, self.attempt == id, error == nil, let chunk,
                      let port = self.listener?.port?.rawValue else { connection.cancel(); return }
                let bytes = buffer + chunk
                guard bytes.count <= 8192 else { connection.cancel(); return }
                let head = String(decoding: bytes, as: UTF8.self)
                guard head.contains("\r\n\r\n") else {
                    if done { connection.cancel() } else { self.receive(connection, id: id, buffer: bytes) }
                    return
                }
                let host = "127.0.0.1:\(port)"
                let lines = head.components(separatedBy: "\r\n")
                let callback = "/auth/callback?state=\(id)&probe=synthetic"
                guard lines.map({ $0.lowercased() }).contains("host: " + host) else {
                    connection.cancel(); return
                }
                let success = self.redirected && lines.first == "GET \(callback) HTTP/1.1"
                var response = "404 Not Found"
                if !self.redirected && lines.first == "GET /probe/\(id) HTTP/1.1" {
                    self.redirected = true
                    response = "302 Found\r\nLocation: http://\(host)\(callback)"
                } else if success { response = "200 OK" }
                let packet = "HTTP/1.1 \(response)\r\nCache-Control: no-store\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                connection.send(content: Data(packet.utf8), completion: .contentProcessed { error in
                    connection.cancel()
                    Task { @MainActor in
                        if success, self.attempt == id, self.busy {
                            self.finish(error == nil ? "모의 복귀 확인 · 127.0.0.1" : "응답 전송 실패")
                        }
                    }
                })
            }
        }
    }

    private func finish(_ message: String) {
        busy = false
        listener?.cancel()
        listener = nil
        pending.forEach { $0.cancel() }
        pending.removeAll()
        session?.cancel()
        session = nil
        window = nil
        status = message
    }
}

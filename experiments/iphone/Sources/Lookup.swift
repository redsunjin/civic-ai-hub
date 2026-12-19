import Foundation
import MCP

enum ProbeError: Error { case invalid }

// Narrow, independent Swift adapter for two synthetic cases. No subprocess or HTTP.
enum Lookup {
    struct Dataset: Decodable, Sendable {
        struct Row: Codable, Sendable {
            let policy_id, title, application_status: String
            let fee_won: Int?
            let category: String
        }
        let data_as_of: String
        let records: [Row]
        let expired_ids: [String]
    }

    struct Evidence: Codable {
        let data_as_of: String
        let items: [Dataset.Row]
        let is_synthetic: Bool
        let retrieved_at: Date
    }

    static let name = "lookup_youth_program"
    static let housing = "SYNTH-BUSAN-YOUTH-002"

    static func run() async throws -> [String] {
        guard let url = Bundle.main.url(forResource: "busan", withExtension: "json") else {
            throw ProbeError.invalid
        }
        let fixture = try JSONDecoder().decode(Dataset.self, from: Data(contentsOf: url))
        let server = Server(name: "civic-iphone-synthetic", version: "0.1")
        let tool = Tool(name: name, description: "두 합성 조회만 허용",
                        inputSchema: ["type": "object", "additionalProperties": false,
                                      "minProperties": 1, "maxProperties": 1,
                                      "properties": ["search": ["const": "무료 교육"],
                                                     "policy_id": ["const": .string(housing)]]],
                        annotations: [.readOnly, .idempotent])
        await server.addTool(tool) { args, _ in
            let items: [Dataset.Row]
            if args == ["search": "무료 교육"] {
                items = fixture.records.filter { $0.category == "교육" && $0.fee_won == 0 }
            } else if args == ["policy_id": .string(housing)] {
                items = fixture.records.filter { $0.policy_id == housing }
            } else {
                return .error("invalid_input")
            }
            guard !items.contains(where: { fixture.expired_ids.contains($0.policy_id) }) else {
                return .error("data_expired")
            }
            let evidence = Evidence(data_as_of: fixture.data_as_of, items: items,
                                    is_synthetic: true, retrieved_at: Date())
            return .text(String(decoding: try JSONEncoder().encode(evidence), as: UTF8.self))
        }
        let client = Client(name: "civic-probe", version: "0.1")
        let (outbound, inbound) = InMemoryTransport.makePair()
        try await server.start(transport: inbound)
        do {
            _ = try await client.connect(transport: outbound)
            guard try await client.listTools().tools.map(\.name) == [name] else {
                throw ProbeError.invalid
            }
            let first = try await client.callTool(name: name, arguments: ["search": "무료 교육"])
            let second = try await client.callTool(name: name, arguments: ["policy_id": .string(housing)])
            let invalid = try await client.callTool(name: name, arguments: ["search": "신청 제출"])
            let rows = try [first, second].map { result -> Evidence in
                guard !result.isError, let text = result.content.first?.textValue else {
                    throw ProbeError.invalid
                }
                let data = try JSONDecoder().decode(Evidence.self, from: Data(text.utf8))
                guard data.is_synthetic, data.data_as_of == fixture.data_as_of else { throw ProbeError.invalid }
                return data
            }
            guard rows[0].items.map(\.policy_id) == ["SYNTH-BUSAN-YOUTH-001", housing],
                  rows[1].items.map(\.policy_id) == [housing],
                  rows[1].items.first?.application_status == "reported_closed",
                  invalid.isError else { throw ProbeError.invalid }
            await client.disconnect()
            await server.stop()
            return ["무료 교육 2건 · 001, 002", "주거 교실 002 · 자료상 접수 종료",
                    "허용 범위 밖 입력 차단", "자료 기준 " + fixture.data_as_of]
        } catch {
            await client.disconnect()
            await server.stop()
            throw error
        }
    }
}

// Optional macOS experiment. Only the Python host can dispatch an MCP request.
import Foundation
import FoundationModels

func send(_ line: String) {
    FileHandle.standardOutput.write(Data((line + "\n").utf8))
}

enum Failure: Error { case invalid }

actor Channel {
    private var used = false

    func request(_ id: String) throws -> String {
        guard !used else { throw Failure.invalid }
        used = true
        send("lookup " + id)
        guard let line = readLine(), !line.isEmpty else { throw Failure.invalid }
        return line
    }
}

struct Lookup: Tool {
    let name = "lookup_youth_program"
    let description = "Look up exactly one synthetic program by the three-digit case number."
    let channel = Channel()

    @Generable
    struct Arguments {
        @Guide(description: "The exact three digits in the question, including leading zeros.",
               .anyOf(["001", "002", "003", "004", "005"]))
        var number: String
    }

    func call(arguments: Arguments) async throws -> String {
        try await channel.request(arguments.number)
    }
}

@Generable
enum Finding {
    case data_expired
    case empty
    case reported_closed
    case target_missing
    case unknown
}

@Generable
struct Report {
    var status: Finding
}

guard CommandLine.arguments.count == 2,
      ["001", "002", "003", "004", "005"].contains(CommandLine.arguments[1]) else { exit(2) }
let model = SystemLanguageModel.default
guard case .available = model.availability else { send("unavailable"); exit(3) }
let session = LanguageModelSession(model: model, tools: [Lookup()], instructions: """
    Call lookup_youth_program exactly once. Return the tool's status value unchanged.
    Do not infer eligibility, dates or application success.
    """)
do {
    let response = try await session.respond(
        to: "Look up synthetic case \(CommandLine.arguments[1]) and report its status.",
        generating: Report.self,
        options: GenerationOptions(samplingMode: .greedy)
    )
    send("finding " + String(describing: response.content.status))
} catch is GeneratedContent.ParsingError {
    send("parse_error")
    exit(4)
} catch {
    send("model_error")
    exit(4)
}

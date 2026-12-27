import Foundation
import FoundationModels

@Generable
struct Period: Encodable {
    @Guide(description: "Copy the complete id unchanged")
    var id: String
    @Guide(description: "Copy start as YYYY-MM-DD")
    var start: String
    @Guide(description: "Copy end as YYYY-MM-DD")
    var end: String
    @Guide(description: "Copy status exactly, without interpreting eligibility")
    var status: String
}

guard case .available = SystemLanguageModel.default.availability,
      let prompt = readLine(), prompt.utf8.count < 512 else { exit(2) }
let session = LanguageModelSession(instructions: """
    Extract the registration period and record identifier from the JSON.
    Copy each field verbatim. Do not infer whether applications are open.
    """)
do {
    let reply = try await session.respond(to: prompt, generating: Period.self,
                                         options: GenerationOptions(samplingMode: .greedy))
    FileHandle.standardOutput.write(try JSONEncoder().encode(reply.content))
} catch { exit(3) }

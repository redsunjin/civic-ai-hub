// One local request. No model-generated command is dispatched here.
import Foundation
import FoundationModels

@Generable
struct Selection {
    @Guide(description: "Copy each approved search term once in its original order. Keep Korean spelling and spaces.")
    var searches: [String]
}

guard case .available = SystemLanguageModel.default.availability else { exit(3) }
guard let prompt = readLine(), prompt.utf8.count <= 4096 else { exit(2) }
let session = LanguageModelSession(instructions: """
    Prepare a read-only lookup_youth_program request. Only the searches array
    supplies search terms. Context rules are constraints, not extra tasks.
    Never infer eligibility or add another lookup.
    """)
do {
    let reply = try await session.respond(to: prompt, generating: Selection.self,
                                         options: GenerationOptions(samplingMode: .greedy))
    FileHandle.standardOutput.write(try JSONEncoder().encode(reply.content.searches))
} catch { exit(4) }

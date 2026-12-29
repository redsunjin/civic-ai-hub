import SwiftUI

@main
struct CivicProbe: App {
    @StateObject private var probe = CallbackProbe()
    @State private var results = ["조회 중…"]
    var body: some Scene {
        WindowGroup {
            NavigationStack {
                List {
                    Section("기기 내 MCP · 합성 자료") {
                        ForEach(results, id: \.self) { Text($0) }
                    }
                    Section("시스템 브라우저") {
                        Button("모의 인증 복귀 검사") { probe.start() }
                            .disabled(probe.busy)
                        Text(probe.status)
                    }
                    Section("아직 확인하지 못한 항목") {
                        Text("ChatGPT Pro 승인 · 실제 AI 대화 · 비용")
                        Text("이 검사는 계정 정보와 API 키를 사용하지 않습니다.")
                            .font(.footnote).foregroundStyle(.secondary)
                    }
                }
                .navigationTitle("시민의 AI · 기기 검사")
                .navigationBarTitleDisplayMode(.inline)
                .task {
                    do { results = try await Lookup.run() }
                    catch { results = ["MCP 근거 불일치 또는 통신 실패"] }
                }
            }
        }
    }
}

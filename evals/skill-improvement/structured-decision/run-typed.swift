import Foundation
import FoundationModels

struct Request: Decodable {
    let id: String
    let shape: String
    let system: String
    let user: String
}

struct Result: Encodable {
    let id: String
    let response: String
}

func responseSchema(_ shape: String) throws -> GenerationSchema {
    let choice = DynamicGenerationSchema(name: "DecisionCode", anyOf: ["PROCEED", "HOLD", "REVIEW"])
    let string = DynamicGenerationSchema(type: String.self)
    var properties = [
        DynamicGenerationSchema.Property(name: "decision", schema: choice),
        DynamicGenerationSchema.Property(name: "memo", description: "Short explanation and evidence limits", schema: string),
    ]
    if shape == "closed" {
        let ids = DynamicGenerationSchema(arrayOf: string)
        properties.append(.init(name: "basis_source_ids", description: "IDs of the decisive documents", schema: ids))
    }
    let root = DynamicGenerationSchema(name: "DecisionResponse", properties: properties)
    return try GenerationSchema(root: root, dependencies: [])
}

guard CommandLine.arguments.count == 2 else {
    FileHandle.standardError.write(Data("Usage: run-typed REQUESTS.jsonl\n".utf8))
    exit(2)
}

let model = SystemLanguageModel.default
guard case .available = model.availability else {
    FileHandle.standardError.write(Data("Apple on-device model: \(model.availability)\n".utf8))
    exit(2)
}
let input = try String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8)
let decoder = JSONDecoder()
let encoder = JSONEncoder()
let options = GenerationOptions(sampling: .greedy, maximumResponseTokens: 400)

for line in input.split(separator: "\n") {
    let request = try decoder.decode(Request.self, from: Data(line.utf8))
    do {
        let session = LanguageModelSession(model: model, instructions: request.system)
        let schema = try responseSchema(request.shape)
        let reply = try await session.respond(to: request.user, schema: schema, options: options)
        let result = try encoder.encode(Result(id: request.id, response: reply.content.jsonString))
        FileHandle.standardOutput.write(result + Data([10]))
    } catch {
        let result = try encoder.encode(Result(id: request.id, response: String(describing: error)))
        FileHandle.standardOutput.write(result + Data([10]))
    }
    FileHandle.standardError.write(Data("\(request.id)\n".utf8))
}

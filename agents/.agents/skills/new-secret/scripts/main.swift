import AppKit
import LocalAuthentication

func stop(_ message: String) -> Never {
    fputs(message + "\n", stderr)
    exit(1)
}

func prompt(_ path: [String]) -> Data {
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let dialog = NSAlert()
    dialog.messageText = "Add a password to Keyfold"
    dialog.informativeText = path.joined(separator: " → ")
    let field = NSSecureTextField(frame: NSRect(x: 0, y: 0, width: 320, height: 24))
    dialog.accessoryView = field
    dialog.addButton(withTitle: "Save")
    dialog.addButton(withTitle: "Cancel").keyEquivalent = "\u{1b}"
    dialog.window.initialFirstResponder = field
    app.activate(ignoringOtherApps: true)
    guard dialog.runModal() == .alertFirstButtonReturn else { stop("Cancelled.") }
    return Data(field.stringValue.utf8)
}

func run() throws {
    let args = CommandLine.arguments
    let path = Array(args.dropFirst(2))
    guard !path.isEmpty, ["--check", "--stdin", "--prompt"].contains(args[1]),
          path.allSatisfy({ !$0.isEmpty && $0 == $0.trimmingCharacters(in: .whitespacesAndNewlines) })
    else { stop("Usage: add (--check|--stdin|--prompt) label [label ...]") }

    let attributes = try FileManager.default.attributesOfItem(atPath: vaultURL.path)
    guard attributes[.type] as? FileAttributeType == .typeRegular else {
        stop("Expected a regular Keyfold vault file.")
    }
    let before = try Data(contentsOf: vaultURL)
    let vault = try Vault.read(vaultURL)
    let paths = vault.entries.map(\.path)
    _ = try Directory(paths: paths)
    do {
        _ = try Directory(paths: paths + [path])
    } catch {
        stop("Path conflicts with an existing secret or folder. Choose a different path.")
    }
    let context = LAContext()
    context.interactionNotAllowed = true
    defer { context.invalidate() }
    let publicKey = try vault.key(context).publicKey
    if args[1] == "--check" {
        print("Keyfold path available.")
        return
    }

    let bytes = args[1] == "--prompt" ? prompt(path) : FileHandle.standardInput.readDataToEndOfFile()
    guard !bytes.isEmpty, !bytes.contains(10), !bytes.contains(13),
          let value = String(data: bytes, encoding: .utf8) else {
        stop("Expected a nonempty, single-line UTF-8 password.")
    }
    let entry = try Entry(path: path, value: value, key: publicKey)

    // Preserve all existing fields, including any metadata unknown to this checkout.
    guard var document = try JSONSerialization.jsonObject(with: before) as? [String: Any],
          var entries = document["entries"] as? [Any] else { throw Failure.invalidInput }
    entries.append(try JSONSerialization.jsonObject(with: JSONEncoder().encode(entry)))
    document["entries"] = entries
    let encoded = try JSONSerialization.data(withJSONObject: document)
    let updated = try JSONDecoder().decode(Vault.self, from: encoded)
    guard updated.wrappedKey == vault.wrappedKey, updated.entries.map(\.path) == paths + [path],
          updated.entries.last?.ciphertext == entry.ciphertext,
          updated.entries.last?.encapsulatedKey == entry.encapsulatedKey else { throw Failure.verification }

    // Serialize cooperating writers and reject a vault changed during the prompt.
    let lock = open(vaultURL.path, O_RDONLY | O_NOFOLLOW | O_EXLOCK | O_NONBLOCK)
    guard lock >= 0 else { stop("Keyfold vault busy or unavailable. Try again.") }
    defer { close(lock) }
    guard try Data(contentsOf: vaultURL) == before else { stop("Keyfold vault changed. Check the path again.") }
    try encoded.write(to: vaultURL, options: .atomic)
    guard try Data(contentsOf: vaultURL) == encoded else { stop("Could not verify the write. Check Keyfold before retrying.") }
    print("Saved and verified the encrypted Keyfold entry.")
}

do {
    try run()
} catch {
    stop("Could not access or update Keyfold. Check the vault and Secure Enclave on this Mac.")
}

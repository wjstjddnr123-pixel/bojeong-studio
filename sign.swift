import Foundation
import CryptoKit
import Darwin
umask(0o077)
let fm=FileManager.default, args=CommandLine.arguments
let keyURL=URL(fileURLWithPath:args[1])
if !fm.fileExists(atPath:keyURL.path) {try Curve25519.Signing.PrivateKey().rawRepresentation.write(to:keyURL,options:.withoutOverwriting)}
let signing=try Curve25519.Signing.PrivateKey(rawRepresentation:Data(contentsOf:keyURL))
let pub=URL(fileURLWithPath:args[2])
if args.count==3 {try signing.publicKey.rawRepresentation.write(to:pub)}
else {
 let release=URL(fileURLWithPath:args[3]);let hash=Data(SHA256.hash(data:try Data(contentsOf:release,options:.mappedIfSafe)))
 let sig=try signing.signature(for:hash)
 let pk=try Curve25519.Signing.PublicKey(rawRepresentation:Data(contentsOf:pub))
 guard pk.isValidSignature(sig,for:hash) else{exit(1)}
 try sig.write(to:release.appendingPathExtension("sig"))
}

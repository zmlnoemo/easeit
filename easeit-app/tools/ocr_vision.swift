import Foundation
import Vision
import ImageIO
import CoreGraphics

let args = CommandLine.arguments
guard args.count > 1 else { print("usage: ocr <image>"); exit(1) }
let url = URL(fileURLWithPath: args[1]) as CFURL
guard let src = CGImageSourceCreateWithURL(url, nil),
      let cg = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
    print("cannot load image"); exit(1)
}
let W = Double(cg.width), H = Double(cg.height)
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
do {
    try handler.perform([request])
} catch {
    print("perform error: \(error)")
}
for obs in request.results ?? [] {
    guard let top = obs.topCandidates(1).first else { continue }
    let b = obs.boundingBox
    let x = b.origin.x * W
    let y = (1 - b.origin.y - b.height) * H
    let w = b.width * W
    let h = b.height * H
    print(String(format: "x=%.0f y=%.0f w=%.0f h=%.0f  %@", x, y, w, h, top.string))
}

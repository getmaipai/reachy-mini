// Intent: Render offline demo speech with native word offsets on a Mac.
import AVFoundation
import Foundation

// One utterance per invocation. Output stays local; no audio is played.
let args = CommandLine.arguments
if args.count != 4 {
    fputs("Usage: swift render.swift TEXT OUTPUT.caf MARKS.json\n", stderr)
    exit(2)
}
let synth = AVSpeechSynthesizer()
let utterance = AVSpeechUtterance(string: args[1])
utterance.voice = AVSpeechSynthesisVoice(language: "en-US")
utterance.rate = 0.48
var file: AVAudioFile?
var done = false
var marks: [[String: Any]] = []
var sampleRate = 0.0
var bytesPerFrame = 0
synth.write(utterance, toBufferCallback: { buffer in
    guard let pcm = buffer as? AVAudioPCMBuffer else { return }
    if pcm.frameLength == 0 { done = true; return }
    do {
        if file == nil {
            sampleRate = pcm.format.sampleRate
            bytesPerFrame = Int(pcm.format.streamDescription.pointee.mBytesPerFrame)
            file = try AVAudioFile(forWriting: URL(fileURLWithPath: args[2]), settings: pcm.format.settings)
        }
        try file!.write(from: pcm)
    } catch {
        fputs("Speech file could not be written; check the output path.\n", stderr)
        exit(1)
    }
}, toMarkerCallback: { markers in
    for m in markers where m.mark == .word {
        marks.append(["byte_offset": m.byteSampleOffset,
                      "text": (args[1] as NSString).substring(with: m.textRange),
                      "text_offset": m.textRange.location])
    }
})
let deadline = Date(timeIntervalSinceNow: 60)
while !done && Date() < deadline { RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.01)) }
guard done && !marks.isEmpty && sampleRate > 0 else {
    fputs("Speech rendering returned no word marks; install an English macOS voice and retry.\n", stderr)
    exit(1)
}
file = nil
let result: [String: Any] = ["sample_rate": sampleRate, "bytes_per_frame": bytesPerFrame, "words": marks]
try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]).write(to: URL(fileURLWithPath: args[3]))

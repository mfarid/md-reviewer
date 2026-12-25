// Reproducible app icon: a reviewed page on the reader's green background.
import AppKit
let output = CommandLine.arguments[1]
try FileManager.default.createDirectory(atPath: output, withIntermediateDirectories: true)
for size in [16, 32, 64, 128, 256, 512, 1024] {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: size, pixelsHigh: size,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    let scale = CGFloat(size) / 1024
    let transform = NSAffineTransform()
    transform.scale(by: scale)
    transform.concat()
    NSColor(calibratedRed: 0.08, green: 0.34, blue: 0.30, alpha: 1).setFill()
    NSBezierPath(roundedRect: NSRect(x: 64, y: 64, width: 896, height: 896), xRadius: 200, yRadius: 200).fill()
    NSColor(calibratedRed: 0.98, green: 0.98, blue: 0.95, alpha: 1).setFill()
    NSBezierPath(roundedRect: NSRect(x: 262, y: 208, width: 500, height: 620), xRadius: 48, yRadius: 48).fill()
    NSColor(calibratedRed: 0.60, green: 0.71, blue: 0.66, alpha: 1).setStroke()
    for (y, width) in [(692, 290), (610, 220), (528, 260)] {
        let line = NSBezierPath()
        line.lineWidth = 26
        line.lineCapStyle = .round
        line.move(to: NSPoint(x: 344, y: y))
        line.line(to: NSPoint(x: 344 + width, y: y))
        line.stroke()
    }
    NSColor(calibratedRed: 0.08, green: 0.40, blue: 0.32, alpha: 1).setStroke()
    let check = NSBezierPath()
    check.lineWidth = 44
    check.lineCapStyle = .round
    check.lineJoinStyle = .round
    check.move(to: NSPoint(x: 394, y: 380))
    check.line(to: NSPoint(x: 472, y: 304))
    check.line(to: NSPoint(x: 626, y: 438))
    check.stroke()
    NSGraphicsContext.restoreGraphicsState()
    let data = bitmap.representation(using: .png, properties: [:])!
    // iconutil expects both standard and Retina names.
    if [16, 32, 128, 256, 512].contains(size) { try data.write(to: URL(fileURLWithPath: "\(output)/icon_\(size)x\(size).png")) }
    if size >= 32 { let logical = size / 2
        if [16, 32, 128, 256, 512].contains(logical) {
            try data.write(to: URL(fileURLWithPath: "\(output)/icon_\(logical)x\(logical)@2x.png"))
        }
    }
}

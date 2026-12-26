import AppKit
let dir=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
try FileManager.default.createDirectory(at:dir,withIntermediateDirectories:true)
for n in [16,32,128,256,512] {
 for scale in [1,2] {
 let w=n*scale
 let rep=NSBitmapImageRep(bitmapDataPlanes:nil,pixelsWide:w,pixelsHigh:w,bitsPerSample:8,samplesPerPixel:4,hasAlpha:true,isPlanar:false,colorSpaceName:.deviceRGB,bytesPerRow:0,bitsPerPixel:0)!
 NSGraphicsContext.saveGraphicsState()
 NSGraphicsContext.current=NSGraphicsContext(bitmapImageRep:rep)
 let c=NSGraphicsContext.current!.cgContext
 c.scaleBy(x:CGFloat(w)/1024,y:CGFloat(w)/1024)
 let tile=NSBezierPath(roundedRect:NSRect(x:73,y:73,width:878,height:878),xRadius:201,yRadius:201)
 NSGradient(starting:NSColor(white:0.23,alpha:1),ending:NSColor(white:0.065,alpha:1))!.draw(in:tile,angle:-82)
 c.translateBy(x:512,y:512)
 for i in 0..<6{
 c.rotate(by:CGFloat.pi/3)
 let p=NSBezierPath()
 p.move(to:NSPoint(x:10,y:346));p.curve(to:NSPoint(x:281,y:196),controlPoint1:NSPoint(x:125,y:346),controlPoint2:NSPoint(x:232,y:276))
 p.line(to:NSPoint(x:-6,y:194));p.line(to:NSPoint(x:-122,y:-4));p.close()
 NSColor(srgbRed:1,green:0.73-Double(i)*0.035,blue:0.55-Double(i)*0.032,alpha:1).setFill();p.fill()
 }
 NSGraphicsContext.restoreGraphicsState()
 try rep.representation(using:.png,properties:[:])!.write(to:dir.appendingPathComponent("icon_\(n)x\(n)"+(scale==2 ? "@2x" : "")+".png"))
 }
}

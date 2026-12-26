import AppKit
import WebKit
import CryptoKit

let fm = FileManager.default
let defaults = UserDefaults.standard
let home = Bundle.main.bundleURL.deletingLastPathComponent()
let res = Bundle.main.resourceURL!
let test = CommandLine.arguments.contains("--smoke")
let smoke = URL(fileURLWithPath:ProcessInfo.processInfo.environment["TMPDIR"] ?? "/tmp").appendingPathComponent("native")
let root = test ? smoke.appendingPathComponent("작업실") : home.appendingPathComponent("작업실")
func alert(_ text:String,_ info:String="",_ cancel:Bool=false)->Bool {
 let a=NSAlert();a.messageText=text;a.informativeText=info;a.addButton(withTitle:"확인")
 if cancel {a.addButton(withTitle:"취소")}
 return a.runModal() == .alertFirstButtonReturn
}
final class Studio:NSObject,NSApplicationDelegate,WKUIDelegate,WKNavigationDelegate,WKScriptMessageHandler {
 var win:NSWindow!
 var web:WKWebView!
 var proc=Process()
 let pipe=Pipe()
 var code="",port=0,closing=false
 var children=[NSWindow]()
 var env=ProcessInfo.processInfo.environment
 func applicationDidFinishLaunching(_ note:Notification){
  NSApp.appearance=NSAppearance(named:.darkAqua)
  let menu=NSMenu()
  func sub(_ label:String,_ items:[(String,Selector,String)])->NSMenu{
   let m=NSMenu(title:label);let top=NSMenuItem();top.submenu=m;menu.addItem(top)
   for (t,a,k) in items {let e=m.addItem(withTitle:t,action:a,keyEquivalent:k);if label=="보정스튜디오"{e.target=self}}
   return m
  }
  _=sub("보정스튜디오",[("작업실 폴더 열기",#selector(showRoot),"o"),("접속 코드 보기",#selector(connection),"k"),("GitHub 저장소 설정…",#selector(repo),","),("업데이트 확인…",#selector(update),""),("보정스튜디오 종료",#selector(quit),"q")])
  _=sub("편집",[("실행 취소",Selector(("undo:")),"z"),("다시 실행",Selector(("redo:")),"Z"),("오려두기",Selector(("cut:")),"x"),("복사",Selector(("copy:")),"c"),("붙여넣기",Selector(("paste:")),"v"),("전체 선택",Selector(("selectAll:")),"a")])
  _=sub("윈도우",[("최소화",#selector(NSWindow.performMiniaturize(_:)),"m"),("닫기",#selector(NSWindow.performClose(_:)),"w")])
  NSApp.mainMenu=menu
  win=NSWindow(contentRect:NSRect(x:0,y:0,width:1280,height:824),styleMask:[.titled,.resizable,.closable,.miniaturizable],backing:.buffered,defer:false)
  win.title="보정스튜디오";win.isReleasedWhenClosed=false;win.minSize=NSSize(width:940,height:680)
  defaults.register(defaults:["repo":"wjstjddnr123-pixel/bojeong-studio"])
  let config=WKWebViewConfiguration()
  config.userContentController.add(self,name:"studio")
  web=WKWebView(frame:win.contentView!.bounds,configuration:config);web.uiDelegate=self;web.navigationDelegate=self
  web.underPageBackgroundColor = .windowBackgroundColor
  win.contentView=web;win.center();win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)
  do {
   if test && !fm.fileExists(atPath:root.path) {try fm.createDirectory(at:root,withIntermediateDirectories:true);try fm.copyItem(at:home.appendingPathComponent("작업실/학습"),to:root.appendingPathComponent("학습"))}
   if !fm.fileExists(atPath:root.appendingPathComponent("학습/루이엔젤/기준.json.gz").path) {
     _=alert("앱 옆의 작업실 폴더를 확인하세요.","처음 설치할 때는 보정스튜디오 폴더 전체를 옮기세요. 업데이트할 때는 기존 작업실 옆에 앱만 교체하세요.");NSApp.terminate(nil);return
   }
   let tmp=root.appendingPathComponent("설정/작업/.임시")
   try fm.createDirectory(at:tmp,withIntermediateDirectories:true)
   let bin=res.appendingPathComponent("runtime/bin")
   env["PATH"]=bin.path+":"+fm.homeDirectoryForCurrentUser.path+"/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
   for k in ["PYTHONPATH","PYTHONHOME","PYTHONSTARTUP"] {env[k]=nil}
   env["TMPDIR"]=tmp.path;env["MPLCONFIGDIR"]=tmp.path+"/mpl";env["GYEOL_ROOT"]=root.path
   env["PYTHONNOUSERSITE"]="1";env["LANG"]="en_US.UTF-8"
   proc.environment=env;proc.currentDirectoryURL=root
   proc.executableURL=bin.appendingPathComponent("python3.12")
   proc.arguments=["-B",res.appendingPathComponent("core/허브/server.py").path]+(test ? ["--test"]:[])
   proc.standardOutput=pipe
   let log=tmp.appendingPathComponent("최근실행.log")
   fm.createFile(atPath:log.path,contents:nil);proc.standardError=try FileHandle(forWritingTo:log)
   proc.terminationHandler={_ in DispatchQueue.main.async{
    if !self.closing {if !test {_=alert("작업실 서버가 종료됐습니다.","18790 포트 사용 여부와 최근실행.log를 확인하세요.")};NSApp.terminate(nil)}
   }}
   try proc.run()
   DispatchQueue.global().async {
    let reply=String(decoding:self.pipe.fileHandleForReading.availableData,as:UTF8.self).split(whereSeparator:{$0.isWhitespace})
    DispatchQueue.main.async {
     guard reply.count>=2,let p=Int(reply[0]) else{return}
     self.port=p;self.code=String(reply[1]);self.web.load(URLRequest(url:URL(string:"http://127.0.0.1:\(p)/#\(self.code)")!))
    }
   }
   if test {DispatchQueue.main.asyncAfter(deadline:.now()+20){NSApp.terminate(nil)}}
  }catch{_=alert("작업실 열기 실패",error.localizedDescription);NSApp.terminate(nil)}
 }
 var checking=false
 func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage){
  let origin=message.frameInfo.securityOrigin
  guard message.webView === web, message.frameInfo.isMainFrame, origin.host=="127.0.0.1",origin.port==port,origin.protocol=="http",let action=message.body as? String else{return}
  switch action {
   case "update":update()
   case "code":connection()
   case "repo":repo()
   case "show":showRoot()
   default:break
  }
 }
 @objc func connection(){_=alert("개인 서버 접속 코드", "http://127.0.0.1:\(port)/\n\(code)\n다른 Mac에서는 SSH 터널로 이 포트를 연결하세요.")}
 @objc func showRoot(){NSWorkspace.shared.open(root)}
 @objc func quit(){NSApp.terminate(nil)}
 @objc func repo(){
  let a=NSAlert();a.messageText="GitHub 업데이트 저장소";a.informativeText="앱 전용 저장소를 지정하세요. 작업실과 학습 자료는 이 Mac에 유지됩니다."
  let f=NSTextField(frame:NSRect(x:0,y:0,width:325,height:26));f.placeholderString="소유자/저장소";f.stringValue=defaults.string(forKey:"repo") ?? "";a.accessoryView=f;a.addButton(withTitle:"저장");a.addButton(withTitle:"취소")
  if a.runModal() == .alertFirstButtonReturn {
   let name=f.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
   if name.isEmpty || name.range(of:"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9._-]*$",options:.regularExpression) != nil {defaults.set(name,forKey:"repo")}else{_=alert("소유자/저장소 형식으로 입력하세요.")}
  }
 }
 @objc func update(){
  guard !checking else{_=alert("업데이트를 확인하고 있습니다.");return}
  guard let r=defaults.string(forKey:"repo"),!r.isEmpty else{repo();return}
  guard alert("최신 앱을 확인하시겠습니까?",r+"의 GitHub 릴리스에서 프로그램과 서명만 받아 확인합니다. 파일 교체는 직접 진행합니다.",true) else{return}
  checking=true
  web.evaluateJavaScript("window.updateState?.(true)")
  let p=Process();p.environment=env;p.executableURL=proc.executableURL;p.arguments=["-B",res.appendingPathComponent("core/download.py").path,r, Bundle.main.object(forInfoDictionaryKey:"CFBundleShortVersionString") as! String]
  let pipe=Pipe();p.standardOutput=pipe
  p.terminationHandler={task in DispatchQueue.main.async{
   self.checking=false;self.web.evaluateJavaScript("window.updateState?.(false)")
   let msg=String(decoding:pipe.fileHandleForReading.readDataToEndOfFile(),as:UTF8.self).trimmingCharacters(in:.whitespacesAndNewlines)
   guard task.terminationStatus==0 else{_=alert("업데이트를 가져올 수 없습니다.",msg);return}
   if msg=="current"{_=alert("최신 버전을 사용하고 있습니다.");return}
   let zip=root.appendingPathComponent("업데이트/BojeongStudio-Mac.zip")
   do{
    let key=try Curve25519.Signing.PublicKey(rawRepresentation:Data(contentsOf:res.appendingPathComponent("update.pub")))
    let data=try Data(contentsOf:zip,options:.mappedIfSafe)
    let sig=try Data(contentsOf:zip.appendingPathExtension("sig"))
    guard key.isValidSignature(sig,for:Data(SHA256.hash(data:data))) else{_=alert("서명이 일치하지 않습니다. 설치하지 마세요.");return}
    _=alert("배포 서명 확인 완료","현재 버전 1.2.0  ·  다운로드 "+msg+"\n작업 종료 후 압축을 풀고 보정스튜디오.app만 교체하세요.")
    NSWorkspace.shared.activateFileViewerSelecting([zip])
   }catch{_=alert("다운로드 파일을 확인할 수 없습니다.")}
  }}
  do{try p.run()}catch{checking=false;web.evaluateJavaScript("window.updateState?.(false)");_=alert(error.localizedDescription)}
 }
 func applicationShouldTerminateAfterLastWindowClosed(_ sender:NSApplication)->Bool{return true}
 func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply{
  if !test && proc.isRunning && !alert("작업실 서버도 함께 종료됩니다.","처리 중인 보정과 다른 Mac의 검수가 끝났는지 확인하세요.",true){win.makeKeyAndOrderFront(nil);return .terminateCancel}
  closing=true;if proc.isRunning{proc.terminate()};return .terminateNow
 }
 func webView(_ w:WKWebView,decidePolicyFor a:WKNavigationAction,decisionHandler:@escaping(WKNavigationActionPolicy)->Void){
  guard let u=a.request.url else{decisionHandler(.cancel);return}
  decisionHandler(u.absoluteString=="about:blank" || (u.scheme=="http" && u.host=="127.0.0.1" && u.port==port) ? .allow:.cancel)
 }
 func webView(_ w:WKWebView,createWebViewWith cfg:WKWebViewConfiguration,for a:WKNavigationAction,windowFeatures:WKWindowFeatures)->WKWebView?{
  let v=WKWebView(frame:.zero,configuration:cfg);v.navigationDelegate=self;v.uiDelegate=self
  let n=NSWindow(contentRect:NSRect(x:0,y:0,width:860,height:720),styleMask:[.titled,.closable,.resizable],backing:.buffered,defer:false)
  n.isReleasedWhenClosed=false;n.contentView=v;n.center();n.makeKeyAndOrderFront(nil);children.removeAll{!$0.isVisible};children.append(n);return v
 }
 func webView(_ w:WKWebView,runJavaScriptAlertPanelWithMessage m:String,initiatedByFrame f:WKFrameInfo,completionHandler:@escaping()->Void){_=alert(m);completionHandler()}
 func webView(_ w:WKWebView,runJavaScriptConfirmPanelWithMessage m:String,initiatedByFrame f:WKFrameInfo,completionHandler:@escaping(Bool)->Void){completionHandler(alert(m,"",true))}
 func webView(_ w:WKWebView,runOpenPanelWith p:WKOpenPanelParameters,initiatedByFrame f:WKFrameInfo,completionHandler:@escaping([URL]?)->Void){let d=NSOpenPanel();d.allowsMultipleSelection=p.allowsMultipleSelection;completionHandler(d.runModal() == .OK ? d.urls:nil)}
 func webView(_ w:WKWebView,didFinish navigation:WKNavigation!){
  if test && w === web {capture(0)}
 }
 func capture(_ i:Int){
  DispatchQueue.main.asyncAfter(deadline:.now()+1.2){
   self.web.takeSnapshot(with:nil){pic,_ in
    if let img=pic,let data=img.tiffRepresentation,let bitmap=NSBitmapImageRep(data:data) {
     try? bitmap.representation(using:.png,properties:[:])?.write(to:smoke.appendingPathComponent("screen\(i).png"))
    }
    if i==2 {NSApp.terminate(nil);return}
    self.web.evaluateJavaScript(i==0 ? "void brandPanel()":"modal.close();void go('library')");self.capture(i+1)
   }
  }
 }
}
let app=NSApplication.shared
let delegate=Studio()
app.delegate=delegate;app.setActivationPolicy(.regular);app.run()

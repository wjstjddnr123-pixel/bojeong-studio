// Photoshop ExtendScript. Set detailCuts to an array of cut numbers before evaluating.
(function (numbers, folder) {
 var units=app.preferences.rulerUnits, dialogs=app.displayDialogs, result=[], doc, scale, key, base;
 function select(poly,feather){
   var p=[];
   for(var i=0;i<poly.length;i+=2)p.push([Math.round(scale*poly[i]),Math.round(scale*poly[i+1])]);
   doc.selection.select(p,SelectionType.REPLACE,0,true);
   if(feather) doc.selection.feather(scale*feather);
 }
 function layer(name){
   var src=doc.layers[0], l;
   if(doc.layers.length==1)l=src.duplicate();
   else {
     var d=new ActionDescriptor();d.putBoolean(charIDToTypeID('Dplc'),true);
     executeAction(charIDToTypeID('MrgV'),d,DialogModes.NO);
     l=doc.activeLayer;
   }
   doc.activeLayer=l;l.name=name;return l;
 }
 function mask(l,poly,r,opacity){
   if(poly)select(poly,r);
   var d=new ActionDescriptor(),ref=new ActionReference();
   d.putClass(charIDToTypeID('Nw  '),charIDToTypeID('Chnl'));
   ref.putEnumerated(charIDToTypeID('Chnl'),charIDToTypeID('Chnl'),charIDToTypeID('Msk '));
   d.putReference(charIDToTypeID('At  '),ref);
   d.putEnumerated(charIDToTypeID('Usng'),charIDToTypeID('UsrM'),charIDToTypeID('RvlS'));
   executeAction(charIDToTypeID('Mk  '),d,DialogModes.NO);
   doc.selection.deselect();l.opacity=opacity||100;
 }
 function openSource(path){
   var f=File(path);
   if(!f.exists)throw Error('Missing '+path);
   for(var j=0;j<app.documents.length;j++)if(app.documents[j].name==f.name && app.documents[j].fullName.fsName==f.fsName)throw Error('Already open: '+f.name);
   return app.open(f);
 }

 function region(l,channel,opacity){
   doc.activeLayer=l;
   doc.selection.load(channel,SelectionType.REPLACE);
   doc.activeChannels=doc.componentChannels;
   mask(l,null,0,opacity);
 }
 function cloneArea(name,poly,r,dx,dy,opacity){
   var l=layer(name);
   l.translate(Math.round(scale*dx),Math.round(scale*dy));
   mask(l,poly,r,opacity);
 }

 function process(n){
   var f=File(folder+'/ctrl/'+n+'.json');f.encoding='UTF-8';
   if(!f.open('r'))throw Error('plan '+n);
   var a=eval('('+f.read()+')');f.close();
   if(File(a.psd).exists||File(a.jpg).exists)throw Error('existing file '+n);
   doc=openSource(a.src);
   if(a.baseline && !File(a.baseline).exists){
     var original=new PNGSaveOptions();original.compression=1;original.interlaced=false;
     doc.saveAs(File(a.baseline),original,true,Extension.LOWERCASE);
   }
   var baseLayer=doc.activeLayer;
   if (baseLayer.isBackgroundLayer)baseLayer.isBackgroundLayer=false;
   baseLayer.name='원본 · '+(a.sourceName||'이보토');
   var group=doc.layerSets.add(),j;group.name='보정';
   var seed=baseLayer.duplicate(group,ElementPlacement.INSIDE);
   seed.name='이보토 기준';doc.activeLayer=seed;
   if(group.name!='보정'||Math.round(doc.width.as('px'))!=a.w||Math.round(doc.height.as('px'))!=a.h)throw Error('wrong doc');
   function stamp(nm){
    var top=group.layers[0];doc.activeChannels=doc.componentChannels;doc.activeLayer=top;
    var l=layer(nm);l.move(top,ElementPlacement.PLACEBEFORE);doc.activeLayer=l;
    if(group.layers[0].name!=nm)throw Error('stack');return l;
   }
   function warp(a,nm){
    var l=stamp(nm);
    l.applyDisplace(a.factor,a.factor,DisplacementMapType.STRETCHTOFIT,UndefinedAreas.REPEATEDGEPIXELS,File(a.map));
    var b=a.box;
    if(b&&(b[0]>0||b[1]>0||b[2]<a.w||b[3]<a.h)){
     doc.selection.select([[b[0],b[1]],[b[2],b[1]],[b[2],b[3]],[b[0],b[3]]]);doc.selection.invert();doc.selection.clear();doc.selection.deselect();
    }
   }
   function healSelection(){
       var fill=new ActionDescriptor();
       fill.putEnumerated(charIDToTypeID('Usng'),charIDToTypeID('FlCn'),stringIDToTypeID('contentAware'));
       fill.putUnitDouble(charIDToTypeID('Opct'),charIDToTypeID('#Prc'),100);
       fill.putEnumerated(charIDToTypeID('Md  '),charIDToTypeID('BlnM'),charIDToTypeID('Nrml'));
       executeAction(charIDToTypeID('Fl  '),fill,DialogModes.NO);
   }
   if(a.ceiling && a.ceiling.length){
     stamp('천장 · 소형 기기');
     for(var ci=0;ci<a.ceiling.length;ci++){
       var box=a.ceiling[ci],x1=box[0]*a.w,y1=box[1]*a.h,x2=box[2]*a.w,y2=box[3]*a.h;
       doc.selection.select([[x1,y1],[x2,y1],[x2,y2],[x1,y2]],SelectionType.REPLACE,0,true);
       doc.selection.feather(Math.max(1,Math.min(4,(x2-x1)/12)));
       healSelection();
       doc.selection.deselect();
     }
   }
   if(a.detail.length){
       var patch=stamp('피부 · 국소 잡티');
       for(var i=0;i<a.detail.length;i++){
         var d=a.detail[i],pts=[],r=Math.max(2,d[2]*a.w);
         for(var z=0;z<40;z++){var th=2*Math.PI*z/40;pts.push([a.w*d[0]+r*Math.cos(th),a.h*d[1]+r*Math.sin(th)]);}
         doc.selection.select(pts,SelectionType.REPLACE,0,true);
         doc.selection.feather(Math.max(.6,r*.25));patch.applyMedianNoise(Math.max(2,Math.round(r*.85)));doc.selection.deselect();
       }
   }
   if(a.healing && a.healing.length){
     stamp('피부 · 국소 정리');
     for(var hi=0;hi<a.healing.length;hi++){
       var shape=a.healing[hi],poly=[];
       for(var pi=0;pi<shape.length;pi++)poly.push([shape[pi][0]*a.w,shape[pi][1]*a.h]);
       doc.selection.select(poly,SelectionType.REPLACE,0,true);
       doc.selection.feather(Math.max(1,Math.min(3,a.w*.0008)));
       healSelection();
       doc.selection.deselect();
     }
   }
   for(var j=0;a.tones && j<a.tones.length;j++){
     var tone=a.tones[j],path=[];
     var tLayer=stamp('명암 · '+tone.part);
     for(var u=0;u<tone.region.length;u++)path.push([a.w*tone.region[u][0],a.h*tone.region[u][1]]);
     doc.selection.select(path,SelectionType.REPLACE,0,true);
     doc.selection.feather(Math.max(1,Math.min(240,tone.feather*a.w)));
     tLayer.adjustBrightnessContrast(tone.light,0);
     doc.selection.deselect();
     tLayer.blendMode=BlendMode.LUMINOSITY;
   }
   if(a.factor)warp(a,(a.manual?'직접 적용 | ':'13 | ')+a.name);
   if(a.exposureCurve && a.exposureCurve.length){
     var spatial=new PNGSaveOptions();spatial.compression=1;spatial.interlaced=false;
     doc.saveAs(File(a.spatial),spatial,true,Extension.LOWERCASE);
     var adjust=stamp('밝기 · 입력 분석');
     adjust.adjustCurves(a.exposureCurve);
     adjust.blendMode=a.studioRGB ? BlendMode.NORMAL : BlendMode.LUMINOSITY;
     adjust.opacity=a.exposureOpacity || 100;
   }
   if(group.layers.length>1)seed.remove();else {seed.name='추가 수정 보류';seed.visible=false;}
   if(doc.layers.length!==2||group.name!='보정')throw Error("nesting");
   doc.activeLayer=group;executeAction(stringIDToTypeID('collapseAllGroupsEvent'),undefined,DialogModes.NO);
   var ps=new PhotoshopSaveOptions();ps.layers=true;ps.maximizeCompatibility=true;ps.embedColorProfile=true;
   doc.saveAs(File(a.psd),ps,true,Extension.LOWERCASE);
   var jpg=new JPEGSaveOptions();jpg.quality=12;jpg.embedColorProfile=true;
   doc.saveAs(File(a.jpg),jpg,true,Extension.LOWERCASE);
   result.push(n+' OK')
 }
 try{
  app.preferences.rulerUnits=Units.PIXELS;app.displayDialogs=DialogModes.NO;
  for(var i=0;i<numbers.length;i++){
   doc=null;
   try{process(numbers[i]);}
   catch(e){result.push(numbers[i]+' ERROR '+e+' line '+e.line);break;}
   finally{if(doc)doc.close(SaveOptions.DONOTSAVECHANGES);}
  }
 }finally{app.preferences.rulerUnits=units;app.displayDialogs=dialogs;}
 return result.join(', ');
})(detailCuts,detailFolder);

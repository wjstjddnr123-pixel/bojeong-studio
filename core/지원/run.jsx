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
   var group=doc.layerSets[0],j;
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
   if(a.v)throw Error('missing venus');
   if(a.factor)warp(a,(a.manual?'직접 적용 | ':'13 | ')+a.name);
   if(doc.layers.length!==2||group.name!='보정')throw Error("nesting");
   doc.activeLayer=group;executeAction(stringIDToTypeID('collapseAllGroupsEvent'),undefined,DialogModes.NO);
   var ps=new PhotoshopSaveOptions();ps.layers=true;ps.embedColorProfile=true;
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

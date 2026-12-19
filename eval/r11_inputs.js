// Chrome Canvas. Kontrol ve özgün kol aynı piksel dizisinden kodlanır.
async ({src,cut}) => {
  const im=await createImageBitmap(await (await fetch(src)).blob(),{imageOrientation:"from-image"});
  const canvas=document.createElement("canvas");
  const scale=Math.min(1,1024/Math.max(im.width,im.height));
  canvas.width=Math.round(im.width*scale);
  canvas.height=Math.round(im.height*scale);
  const ctx=canvas.getContext("2d");
  ctx.drawImage(im,0,0,canvas.width,canvas.height);
  im.close();
  const jpeg=()=>canvas.toDataURL("image/jpeg",0.8).split(",")[1];
  const original=jpeg();
  if (!cut) return {original};
  if (canvas.height!==1024 || canvas.width>=1024) throw Error("Beklenmeyen yön");
  // Kaynaklar 90 derece dönük. Dik okuma yönündeki sağ kenar altta.
  const before=ctx.getImageData(0,0,canvas.width,cut).data;
  ctx.fillStyle="#fff";
  ctx.fillRect(0,cut,canvas.width,canvas.height-cut);
  const after=ctx.getImageData(0,0,canvas.width,cut).data;
  if (!before.every((n,i)=>n===after[i])) throw Error("İşlem bölgesi değişti");
  return {original,masked:jpeg()};
}

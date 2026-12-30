
// Each file covers at most eight distinct conditions. Match the entire
// original header again after selecting a validated slice of the block.
let previous;
export function readSlice(file,header,which){
  if (previous?.file!==file){
    const bytes=readFileSync(file);
    assert(bytes.length<=MAX && digest(bytes)===which.hash);
    previous={file,hash:which.hash,raw:zstdDecompressSync(bytes,{maxOutputLength:MAX})};
  }
  assert(previous.hash===which.hash && Number.isSafeInteger(which.at) &&
         Number.isSafeInteger(which.size) && which.at>=0 && which.size>0 &&
         which.at+which.size<=previous.raw.length);
  const obj=JSON.parse(previous.raw.subarray(which.at,which.at+which.size));
  assert.deepEqual(obj.header,header,'wrong seed, lane or roster');
  return restoreLayout(obj.data);
}

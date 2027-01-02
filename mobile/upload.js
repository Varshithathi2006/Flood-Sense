// The SDK 58 Expo fetch encoder reads bytes() and rejects URI-only parts.
// Keep the queue's existing extensionless "photo" file and supply its MIME separately.
function reportBody(uri, loc, FileClass, FormClass = FormData) {
  const {latitude,longitude,mime} = loc;
  if (!["image/jpeg","image/png"].includes(mime)) throw Error("Unsupported queued image type");
  const file = new FileClass(uri);
  const body = new FormClass();
  body.append("image", {
    name: mime==="image/png" ? "photo.png" : "photo.jpg",
    type: mime,
    bytes: () => file.bytes()
  });
  body.append("latitude",String(latitude));
  body.append("longitude",String(longitude));
  return body;
}
module.exports = {reportBody};

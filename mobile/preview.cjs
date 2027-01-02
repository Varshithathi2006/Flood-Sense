// Test builds only. Require a literal RFC1918 address and the dedicated preview port.
function previewOrigin(host,port="8081") {
  if (port!=="8081" && port!=="8082" && port!=="8083") return "";
  if (!host || !/^\d{1,3}(\.\d{1,3}){3}$/.test(host)) return "";
  const parts = host.split(".").map(Number);
  if (parts.join(".") !== host || parts.some(n => n > 255)) return "";
  const [a,b] = parts;
  if (a===10 || (a===172 && b>=16 && b<=31) || (a===192 && b===168))
    return "http://"+host+":"+port;
  return "";
}
module.exports = {previewOrigin};

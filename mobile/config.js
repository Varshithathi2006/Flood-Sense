function validApiOrigin(value) {
  if (typeof value !== "string" || value.length > 255 || value !== value.trim()) return false;
  const match = /^https:\/\/([a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?)(?::([1-9][0-9]{0,4}))?$/.exec(value);
  if (!match || !match[1] || match[1].includes("..")) return false;
  const host=match[1].toLowerCase();
  if(host==="localhost" || host.endsWith(".localhost") || host.endsWith(".local")) return false;
  if(/^\d+(?:\.\d+){3}$/.test(host)){
    const octets=host.split(".").map(Number);
    if(octets.some(n=>n<0||n>255)) return false;
    const [a,b]=octets;
    if(a===0 || a===10 || a===127 || a===169&&b===254 || a===172&&b>=16&&b<=31 ||
      a===192&&b===168 || a>=224) return false;
  }
  if (match[2] && Number(match[2]) > 65535) return false;
  const labels=match[1].split(".");
  if(labels.some(label=>label.length>63 || label.startsWith("-") || label.endsWith("-"))) return false;
  return true;
}
module.exports={validApiOrigin};

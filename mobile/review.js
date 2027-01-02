// Pair the current local original with its own report only.
function originalFor(source,report) {
  return source?.id && source.id===report.id ? source.uri : null;
}

function supportedPassages(report) {
  return report.incident_report.prioritized_actions.map(action =>
    report.retrieved_protocols.find(row =>
      row.url && row.citation_tag && row.content &&
      row.citation_tag+" "+row.url===action.citation && row.content===action.action_details)
  ).filter(Boolean);
}

module.exports={originalFor,supportedPassages};

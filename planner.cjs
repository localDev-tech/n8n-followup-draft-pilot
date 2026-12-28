// Pure draft planning. No messages, calendar writes or external API calls.
function planBatch(events, slots, now) {
  if (!Array.isArray(events) || !Array.isArray(slots) || !Number.isFinite(Date.parse(now))) {
    throw new Error('Events, slots and a valid current time are required');
  }
  const seen = new Map(), reserved = new Set(), results = [];
  const available = [...new Set(slots.map(s=>Date.parse(s)).filter(t=>Number.isFinite(t) &&
    t>Date.parse(now)))].sort((a,b)=>a-b).map(t=>new Date(t).toISOString());
  for (const event of events) {
    if (!event || typeof event.id !== 'string' || !event.id.trim() ||
        !['missed_call','form'].includes(event.source) ||
        typeof event.contact !== 'string' || !event.contact.trim() ||
        typeof event.budget !== 'number' || !Number.isFinite(event.budget) || event.budget < 0) {
      results.push({status:'invalid', review_required:true}); continue;
    }
    const key = event.id.trim();
    const fingerprint = JSON.stringify([event.source,event.contact.trim(),event.budget]);
    if (seen.has(key)) {
      results.push({id:key,status:seen.get(key)===fingerprint?'duplicate':'conflict',review_required:true});
      continue;
    }
    seen.set(key,fingerprint);
    const qualified = event.budget >= 1000;
    const slot = qualified ? available.find(s=>!reserved.has(s)) : null;
    if (slot) reserved.add(slot);
    results.push({id:key,status:'draft',priority:qualified?'qualified':'needs_review',
      proposed_slot:slot||null,review_required:true,
      follow_up:qualified?'Thanks for your enquiry. We can discuss the next steps at the proposed time.':
        'Thanks for your enquiry. Could you share a little more about your requirements?'});
  }
  return results;
}

module.exports = {planBatch};

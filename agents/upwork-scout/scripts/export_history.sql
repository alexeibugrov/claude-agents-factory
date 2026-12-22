-- Historical jobs for the screener evals, one JSON object per line (README: Historical evaluations).
-- Read-only. Personal-data fields are dropped here, so they never leave the VM.
SELECT json_build_object(
  'record', j.raw - 'contactName' - 'contactEmail' - 'contactPhone' - 'extractedEmails'
                  - 'extractedPhones' - 'extractedUrls' - 'socialProfiles',
  'status', p.status,
  'reason', p.reason,
  'searches', (SELECT coalesce(json_agg(s.search_name ORDER BY s.first_seen_at), '[]'::json)
               FROM job_searches s WHERE s.job_id = j.job_id),
  'offered', o.job_id IS NOT NULL,
  'requested', o.requested_at IS NOT NULL,
  'delivered', EXISTS (SELECT 1 FROM proposals pr WHERE pr.job_id = j.job_id AND pr.delivered_at IS NOT NULL),
  'submitted', EXISTS (SELECT 1 FROM submissions sb WHERE sb.job_id = j.job_id),
  'screening', (SELECT json_build_object('score', sc.score, 'specialization', sc.specialization,
                                         'prompt_sha', sc.prompt_sha)
                FROM screenings sc WHERE sc.job_id = j.job_id ORDER BY sc.created_at DESC LIMIT 1)
)
FROM jobs j JOIN pipeline p USING (job_id) LEFT JOIN offers o USING (job_id)
ORDER BY j.first_seen_at;

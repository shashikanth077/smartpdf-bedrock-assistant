import { useEffect, useState } from "react";
import { getReadiness } from "../../api/documents";

/** Tells the user when the backend runs without AWS AI services configured. */
export default function ConfigBanner() {
  const [checks, setChecks] = useState(null);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    getReadiness()
      .then((r) => setChecks(r.checks))
      .catch(() => setChecks(null));
  }, []);

  if (dismissed || !checks) return null;
  const aiReady = checks.knowledge_base_configured && checks.model_configured;
  if (aiReady && checks.s3_bucket_configured) return null;

  return (
    <div className="alert alert-warning alert-dismissible small mb-3" role="status">
      <strong>Demo mode:</strong>{" "}
      {!checks.s3_bucket_configured
        ? "the server has no S3 bucket configured, so uploads will fail."
        : "AWS Bedrock is not configured yet. Uploads work, but documents stay “Uploaded” and questions are disabled."}{" "}
      See <code>docs/AWS_SETUP.md</code>.
      <button type="button" className="btn-close" aria-label="Dismiss" onClick={() => setDismissed(true)} />
    </div>
  );
}

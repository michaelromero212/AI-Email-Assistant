import { useState, useCallback } from "react";
import { apiFetch, ApiSession } from "../lib/api";

export interface EnrichedEmail {
  id: string;
  subject: string;
  from_name: string;
  from_address: string;
  received_datetime: string;
  body_preview: string;
  body_content: string;
  is_read: boolean;
  importance: string;
  conversation_id: string;
  has_attachments: boolean;
  // Enrichment
  priority_score: number;
  priority_reason: string;
  reference_tags: string[];
  project_tags: string[];
  needs_reply: boolean;
  already_replied: boolean;
  reply_urgency: "low" | "medium" | "high" | "critical";
  sender_role: string;
  detected_deadline: string | null;
  hours_since_received: number;
}

interface EnrichedResponse {
  emails: EnrichedEmail[];
  count: number;
  enriched_at: string;
  ai_warning: string | null;
}

export const useEnrichedEmails = (session: ApiSession) => {
  const [emails, setEmails] = useState<EnrichedEmail[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [aiWarning, setAiWarning] = useState<string | null>(null);
  const [enrichedAt, setEnrichedAt] = useState<string | null>(null);

  const fetchEnrichedEmails = useCallback(
    async (top: number = 20) => {
      setLoading(true);
      setError(null);
      try {
        const data = await apiFetch<EnrichedResponse>(`/emails/enriched?top=${top}`, session);
        setEmails(data.emails);
        setEnrichedAt(data.enriched_at);
        setAiWarning(data.ai_warning ?? null);
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setLoading(false);
      }
    },
    [session]
  );

  return { emails, loading, error, aiWarning, enrichedAt, fetchEnrichedEmails };
};

import { useMemo, useState } from "react";
import { EnrichedEmail } from "../hooks/useEnrichedEmails";

interface Props {
  emails: EnrichedEmail[];
  onSelectEmail: (email: EnrichedEmail) => void;
}

type TagType = "project" | "reference";

const TAG_TYPES: Record<
  TagType,
  { label: string; empty: string; active: string; pill: string; pillSelected: string; heading: string }
> = {
  project: {
    label: "Projects",
    empty: "No projects detected",
    active: "bg-emerald-600 text-white",
    pill: "bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100",
    pillSelected: "bg-emerald-600 text-white border-emerald-600",
    heading: "bg-emerald-100 text-emerald-700",
  },
  reference: {
    label: "References",
    empty: "No invoices, tickets, or order numbers detected",
    active: "bg-indigo-600 text-white",
    pill: "bg-indigo-50 text-indigo-700 border-indigo-200 hover:bg-indigo-100 font-mono",
    pillSelected: "bg-indigo-600 text-white border-indigo-600 font-mono",
    heading: "bg-indigo-100 text-indigo-700 font-mono",
  },
};

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
  });
}

function groupByTag(emails: EnrichedEmail[], key: "project_tags" | "reference_tags") {
  const map: Record<string, EnrichedEmail[]> = {};
  emails.forEach((email) => {
    email[key].forEach((tag) => {
      (map[tag] ??= []).push(email);
    });
  });
  return map;
}

export const TagView = ({ emails, onSelectEmail }: Props) => {
  const [selectedTag, setSelectedTag] = useState<string | null>(null);
  const [tagType, setTagType] = useState<TagType>("project");

  const maps = useMemo(
    () => ({
      project: groupByTag(emails, "project_tags"),
      reference: groupByTag(emails, "reference_tags"),
    }),
    [emails]
  );

  const activeMap = maps[tagType];
  const activeTags = Object.keys(activeMap).sort(
    (a, b) => activeMap[b].length - activeMap[a].length || a.localeCompare(b)
  );
  const filteredEmails = selectedTag
    ? [...(activeMap[selectedTag] ?? [])].sort((a, b) => b.priority_score - a.priority_score)
    : [];
  const cfg = TAG_TYPES[tagType];

  const untaggedCount = emails.filter(
    (e) => e.reference_tags.length === 0 && e.project_tags.length === 0
  ).length;

  const projectCount = Object.keys(maps.project).length;
  const referenceCount = Object.keys(maps.reference).length;

  return (
    <div className="flex h-full gap-4">
      {/* Left: Tag list */}
      <div className="w-56 flex-shrink-0 flex flex-col">
        {/* Toggle */}
        <div className="flex rounded-lg border border-slate-200 overflow-hidden mb-3">
          {(Object.keys(TAG_TYPES) as TagType[]).map((type) => (
            <button
              key={type}
              onClick={() => {
                setTagType(type);
                setSelectedTag(null);
              }}
              className={`flex-1 py-1.5 text-xs font-semibold transition-colors ${
                tagType === type ? TAG_TYPES[type].active : "bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {TAG_TYPES[type].label}
            </button>
          ))}
        </div>

        {/* Tag pills */}
        <div className="flex-1 overflow-y-auto space-y-1">
          {activeTags.length === 0 ? (
            <p className="text-xs text-slate-400 text-center py-8 px-2">{cfg.empty}</p>
          ) : (
            activeTags.map((tag) => {
              const isSelected = selectedTag === tag;
              return (
                <button
                  key={tag}
                  onClick={() => setSelectedTag(isSelected ? null : tag)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg border text-sm font-medium transition-colors ${
                    isSelected ? cfg.pillSelected : cfg.pill
                  }`}
                >
                  <span className="truncate">{tag}</span>
                  <span
                    className={`ml-2 flex-shrink-0 text-xs rounded-full w-5 h-5 flex items-center justify-center ${
                      isSelected ? "bg-white/20" : "bg-white/60"
                    }`}
                  >
                    {activeMap[tag].length}
                  </span>
                </button>
              );
            })
          )}
        </div>

        {untaggedCount > 0 && (
          <div className="mt-3 pt-3 border-t border-slate-200">
            <p className="text-xs text-slate-400 text-center">
              {untaggedCount} email{untaggedCount !== 1 ? "s" : ""} untagged
            </p>
          </div>
        )}
      </div>

      {/* Right: Email list for selected tag */}
      <div className="flex-1 overflow-y-auto">
        {!selectedTag ? (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <div className="text-4xl mb-3">🏷️</div>
            <p className="text-slate-500 text-sm font-medium">Select a tag to view related emails</p>
            <p className="text-slate-400 text-xs mt-1">
              {projectCount} project{projectCount !== 1 ? "s" : ""} · {referenceCount} reference
              {referenceCount !== 1 ? "s" : ""} detected
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            <div className="flex items-center gap-2 mb-3">
              <span className={`text-sm font-bold px-2 py-0.5 rounded ${cfg.heading}`}>{selectedTag}</span>
              <span className="text-xs text-slate-500">
                {filteredEmails.length} email{filteredEmails.length !== 1 ? "s" : ""}
              </span>
            </div>

            {filteredEmails.map((email) => (
              <button
                key={email.id}
                onClick={() => onSelectEmail(email)}
                className="w-full text-left rounded-xl border border-slate-200 bg-white p-3 hover:border-slate-300 hover:shadow-sm transition-all"
              >
                <div className="flex items-start justify-between gap-2 mb-1">
                  <span
                    className={`text-sm font-semibold truncate ${
                      !email.is_read ? "text-slate-900" : "text-slate-600"
                    }`}
                  >
                    {email.subject}
                  </span>
                  <span className="flex-shrink-0 text-xs font-bold text-slate-500 bg-slate-100 rounded px-1.5">
                    P{email.priority_score}
                  </span>
                </div>
                <div className="text-xs text-slate-500 flex items-center justify-between">
                  <span>
                    {email.from_name}
                    {email.sender_role !== "Unknown" && (
                      <span className="ml-1 text-blue-600">· {email.sender_role}</span>
                    )}
                  </span>
                  <span>{formatDate(email.received_datetime)}</span>
                </div>
                {email.detected_deadline && (
                  <span className="mt-1.5 inline-block text-xs bg-red-100 text-red-700 px-1.5 py-0.5 rounded">
                    📅 Due {email.detected_deadline}
                  </span>
                )}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

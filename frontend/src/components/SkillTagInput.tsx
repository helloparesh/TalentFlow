import { useEffect, useId, useState } from "react";
import { Plus, X } from "lucide-react";
import { apiRequest } from "../api/client";

interface SkillTagInputProps {
  label: string;
  skills: string[];
  onChange: (next: string[]) => void;
  hint?: string;
}

export function SkillTagInput({ label, skills, onChange, hint }: SkillTagInputProps) {
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const inputId = useId();
  const hintId = useId();

  useEffect(() => {
    const trimmed = query.trim();
    if (!trimmed) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await apiRequest<string[]>(`/skills/suggest?q=${encodeURIComponent(trimmed)}&limit=6`);
        setSuggestions(res.filter((s) => !skills.some((ex) => ex.toLowerCase() === s.toLowerCase())));
      } catch {
        setSuggestions([]);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query, skills]);

  const addSkill = (value: string) => {
    const clean = value.trim();
    if (!clean) return;
    if (!skills.some((s) => s.toLowerCase() === clean.toLowerCase())) {
      onChange([...skills, clean]);
    }
    setQuery("");
    setSuggestions([]);
  };

  const removeSkill = (target: string) => {
    onChange(skills.filter((s) => s !== target));
  };

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={inputId} className="text-sm font-medium text-slate-800">
        {label}
      </label>
      {hint && (
        <span id={hintId} className="text-xs text-slate-500">
          {hint}
        </span>
      )}
      <div className="flex gap-2">
        <input
          id={inputId}
          type="text"
          value={query}
          aria-describedby={hint ? hintId : undefined}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.nativeEvent.isComposing) {
              e.preventDefault();
              addSkill(query);
            }
          }}
          placeholder="Type skill (e.g. Python, FastAPI, Docker)..."
          className="tf-input min-h-11 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
        />
        <button
          type="button"
          onClick={() => addSkill(query)}
          className="inline-flex min-h-11 items-center gap-1 rounded-lg border border-slate-300 bg-slate-50 px-3 text-sm font-medium text-slate-700 hover:bg-slate-100"
        >
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add
        </button>
      </div>
      {suggestions.length > 0 && (
        <div className="flex flex-wrap gap-1.5 pt-1" role="region" aria-label="Skill autocomplete suggestions">
          {suggestions.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => addSkill(s)}
              className="rounded-md border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-800 hover:bg-indigo-100"
            >
              + {s}
            </button>
          ))}
        </div>
      )}
      {skills.length > 0 && (
        <ul className="flex flex-wrap gap-1.5 pt-1" aria-label="Selected skills">
          {skills.map((skill) => (
            <li
              key={skill}
              className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-800"
            >
              <span>{skill}</span>
              <button
                type="button"
                onClick={() => removeSkill(skill)}
                aria-label={`Remove ${skill}`}
                className="rounded-full p-0.5 text-slate-500 hover:bg-slate-200 hover:text-slate-900"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

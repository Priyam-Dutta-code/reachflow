"use client";

/**
 * Bring your own leads — manual add + CSV import.
 * Counts against the same monthly lead quota as generation; the API dedupes
 * by email and lands suppressed addresses as unsubscribed.
 */
import { Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { useToast } from "@/components/ui/Toast";
import { apiFetch } from "@/lib/auth-client";

type ImportLead = {
  name: string;
  email: string;
  company: string;
  title: string;
  location: string;
  industry: string;
  phone: string;
  website: string;
  linkedin_url: string;
  notes: string;
};

const HEADER_MAP: Record<string, keyof ImportLead> = {
  name: "name",
  full_name: "name",
  contact: "name",
  email: "email",
  email_address: "email",
  company: "company",
  organisation: "company",
  organization: "company",
  title: "title",
  role: "title",
  job_title: "title",
  location: "location",
  city: "location",
  industry: "industry",
  phone: "phone",
  website: "website",
  url: "website",
  linkedin: "linkedin_url",
  linkedin_url: "linkedin_url",
  notes: "notes",
  note: "notes",
};

/** Minimal RFC-4180-ish CSV parser (quoted fields, embedded commas/newlines). */
export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (inQuotes) {
      if (char === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          inQuotes = false;
        }
      } else {
        field += char;
      }
    } else if (char === '"') {
      inQuotes = true;
    } else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n" || char === "\r") {
      if (char === "\r" && text[i + 1] === "\n") i += 1;
      row.push(field);
      field = "";
      if (row.some((cell) => cell.trim())) rows.push(row);
      row = [];
    } else {
      field += char;
    }
  }
  row.push(field);
  if (row.some((cell) => cell.trim())) rows.push(row);
  return rows;
}

export function csvToLeads(text: string): ImportLead[] {
  const rows = parseCsv(text.replace(/^﻿/, ""));
  if (rows.length < 2) return [];
  const headers = rows[0].map((header) => HEADER_MAP[header.trim().toLowerCase().replace(/[\s-]+/g, "_")]);
  if (!headers.includes("email")) return [];
  return rows.slice(1, 501).map((cells) => {
    const lead: ImportLead = {
      name: "", email: "", company: "", title: "", location: "",
      industry: "", phone: "", website: "", linkedin_url: "", notes: "",
    };
    headers.forEach((key, index) => {
      if (key) lead[key] = (cells[index] || "").trim().slice(0, 255);
    });
    lead.notes = lead.notes.slice(0, 1000);
    return lead;
  });
}

export function LeadImport({ onImported }: { onImported: () => void | Promise<void> }) {
  const { toast } = useToast();
  const fileRef = useRef<HTMLInputElement>(null);
  const [manual, setManual] = useState({ name: "", email: "", company: "" });
  const [adding, setAdding] = useState(false);
  const [importing, setImporting] = useState(false);
  const [pending, setPending] = useState<ImportLead[] | null>(null);
  const [fileName, setFileName] = useState("");

  async function addManual() {
    if (!/^\S+@\S+\.\S+$/.test(manual.email.trim())) {
      toast("Enter a valid email address for the lead.", "error");
      return;
    }
    setAdding(true);
    try {
      await apiFetch("/api/leads", {
        method: "POST",
        body: JSON.stringify({
          name: manual.name.trim(),
          email: manual.email.trim(),
          company: manual.company.trim(),
        }),
      });
      setManual({ name: "", email: "", company: "" });
      toast("Lead added.", "success");
      await onImported();
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not add that lead.", "error");
    } finally {
      setAdding(false);
    }
  }

  async function onFile(file: File) {
    const text = await file.text();
    const leads = csvToLeads(text);
    if (leads.length === 0) {
      toast("That CSV needs a header row with an email column (name, email, company…).", "error");
      setPending(null);
      return;
    }
    setFileName(file.name);
    setPending(leads);
  }

  async function runImport() {
    if (!pending) return;
    setImporting(true);
    try {
      const result = await apiFetch<{
        added: number;
        duplicates_skipped: number;
        invalid_skipped: number;
        quota_limited: number;
      }>("/api/leads/import", { method: "POST", body: JSON.stringify({ leads: pending }) });
      const bits = [`Imported ${result.added} lead${result.added === 1 ? "" : "s"}`];
      if (result.duplicates_skipped) bits.push(`${result.duplicates_skipped} duplicates skipped`);
      if (result.invalid_skipped) bits.push(`${result.invalid_skipped} invalid skipped`);
      if (result.quota_limited) bits.push(`${result.quota_limited} held back by quota`);
      toast(bits.join(" · ") + ".", result.quota_limited ? "info" : "success");
      setPending(null);
      setFileName("");
      if (fileRef.current) fileRef.current.value = "";
      await onImported();
    } catch (error) {
      toast(error instanceof Error ? error.message : "Import failed.", "error");
    } finally {
      setImporting(false);
    }
  }

  return (
    <Card className="p-5">
      <h2 className="font-display text-lg font-semibold text-ink">Bring your own leads</h2>
      <p className="mt-1 text-sm leading-6 text-muted">
        Add one by hand or import a CSV (header row with at least an{" "}
        <span className="font-mono text-body-sm">email</span> column; name, company, title, and
        location are picked up too). Imports count against your monthly lead quota, duplicates
        are skipped, and anyone who previously unsubscribed stays suppressed.
      </p>

      <div className="mt-4 grid gap-4 md:grid-cols-4">
        <Field label="Name" htmlFor="m_name">
          <Input id="m_name" value={manual.name} onChange={(e) => setManual({ ...manual, name: e.target.value })} />
        </Field>
        <Field label="Email" htmlFor="m_email">
          <Input id="m_email" type="email" value={manual.email} onChange={(e) => setManual({ ...manual, email: e.target.value })} />
        </Field>
        <Field label="Company" htmlFor="m_company">
          <Input id="m_company" value={manual.company} onChange={(e) => setManual({ ...manual, company: e.target.value })} />
        </Field>
        <div className="flex items-end">
          <Button loading={adding} onClick={() => void addManual()} className="w-full md:w-auto">
            Add lead
          </Button>
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-line pt-4">
        <input
          ref={fileRef}
          type="file"
          accept=".csv,text/csv"
          className="hidden"
          aria-label="Choose a CSV file to import"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void onFile(file);
          }}
        />
        <Button variant="secondary" onClick={() => fileRef.current?.click()}>
          <Upload className="h-4 w-4" /> Choose CSV
        </Button>
        {pending ? (
          <>
            <span className="text-sm text-muted">
              {fileName}: {pending.length} row{pending.length === 1 ? "" : "s"} ready
            </span>
            <Button loading={importing} onClick={() => void runImport()}>
              Import {pending.length} leads
            </Button>
            <Button
              variant="ghost"
              onClick={() => {
                setPending(null);
                setFileName("");
                if (fileRef.current) fileRef.current.value = "";
              }}
            >
              Cancel
            </Button>
          </>
        ) : (
          <span className="text-sm text-muted">Up to 500 rows per import.</span>
        )}
      </div>
    </Card>
  );
}

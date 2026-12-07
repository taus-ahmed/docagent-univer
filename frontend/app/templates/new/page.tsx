"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import TemplateEditor from "@/components/templates/TemplateEditor";

function Editor() {
  // ?draft=1: a template made from an Excel file or a sample document
  return <TemplateEditor fromDraft={useSearchParams().has("draft")} />;
}

export default function NewTemplatePage() {
  return <Suspense><Editor /></Suspense>;
}

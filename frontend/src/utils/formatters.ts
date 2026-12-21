/** Shared display formatters for Academic Year, Class (1-8), and Section (A, B, C). */

export function formatAcademicYear(label?: string | null): string {
  if (!label) return '2026–2027';
  return label.trim().replace(/-/g, '–');
}

export function formatClassLabel(classValue?: string | null): string {
  if (!classValue) return 'Unassigned';
  const cleaned = classValue.trim();
  if (/^[1-8]$/.test(cleaned)) {
    return `Class ${cleaned}`;
  }
  if (/^class\s+[1-8]$/i.test(cleaned)) {
    return `Class ${cleaned.replace(/^class\s+/i, '').trim()}`;
  }
  return cleaned;
}

export function formatSectionLabel(sectionValue?: string | null): string {
  if (!sectionValue) return 'Unassigned';
  const cleaned = sectionValue.trim();
  if (/^[abc]$/i.test(cleaned)) {
    return `Section ${cleaned.toUpperCase()}`;
  }
  if (/^section\s+[abc]$/i.test(cleaned)) {
    return `Section ${cleaned.replace(/^section\s+/i, '').trim().toUpperCase()}`;
  }
  return cleaned;
}

export function formatClassSection(
  classValue?: string | null,
  sectionValue?: string | null
): string {
  if (!classValue && !sectionValue) return 'Unassigned';
  if (classValue && !sectionValue) return formatClassLabel(classValue);
  if (!classValue && sectionValue) return formatSectionLabel(sectionValue);
  return `${formatClassLabel(classValue)} - ${formatSectionLabel(sectionValue)}`;
}

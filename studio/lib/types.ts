export type MediaMember = {
  asset_id: string;
  path: string;
  legacy_name?: string;
  role?: string;
  variant_index?: number;
};

export type Work = {
  work_id: string;
  catalog?: {
    title?: string;
    description?: string;
    keywords?: string[];
    work_group?: string;
    technique?: string;
    object_type?: string;
    materials?: string[];
    series?: string | null;
    slug?: string;
    language?: string;
  };
  creation_year?: {
    value?: number | string | null;
    source?: string | null;
    confidence?: number | null;
    needs_review?: boolean;
  };
  technique?: {
    value?: string | null;
    source?: string | null;
    needs_review?: boolean;
  };
  also_on?: string[];
  capture?: {
    datetime?: string | null;
    source?: string | null;
    location?: {
      lat?: number;
      lon?: number;
      alt?: number;
      accuracy_m?: number;
      source?: string;
    } | null;
    device?: { make?: string; model?: string };
  };
  presentation?: {
    frontal_asset_id?: string | null;
    status?: string;
    confidence?: number;
    source?: string;
    needs_review?: boolean;
    notes?: string;
  };
  members?: {
    stills?: MediaMember[];
    framed?: MediaMember[];
    videos?: MediaMember[];
  };
  enrichment?: {
    notes?: string;
    multi_work?: boolean;
    year_needs_review?: boolean;
    technique_needs_review?: boolean;
  };
};

export type CatalogFile = {
  schema?: string;
  updated_at?: string;
  work_count?: number;
  asset_count?: number;
  works?: Work[];
};

export type FlatAsset = {
  key: string;
  work_id: string;
  asset_id: string;
  path: string;
  role: string;
  kind: "still" | "video" | "framed";
  year: string;
  title: string;
  member_count: number;
};

export type WorkPatch = {
  work_id: string;
  title?: string;
  description?: string;
  keywords?: string[];
  also_on?: string[];
  work_group?: string;
  year?: string | number;
  technique?: string;
  object_type?: string;
  materials?: string[];
  notes?: string;
  frontal_asset_id?: string | null;
  set_frontal?: string;
  capture?: {
    datetime?: string | null;
    location?: { lat: number; lon: number } | null;
    device_text?: string | null;
  };
};

export type Plan = {
  project?: string;
  updated?: string;
  north_star?: string;
  constants?: Record<string, string | number>;
  phases?: Array<{ id: string; title: string; status: string; goal?: string }>;
  milestones?: Array<{ id: string; phase?: string; status: string; title: string }>;
  test_phases?: Array<{ id: string; title: string; status: string; checks?: string[] }>;
  learnings?: Array<{ id: string; date?: string; title: string; text: string }>;
  todos?: Array<{ id: string; phase?: string; status: string; title: string }>;
};

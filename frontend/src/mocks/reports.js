// Sample data with exactly the shape of the real API (backend/app/services/report_service.py
// and review_ai_service.py). Project names are invented. Used when VITE_USE_MOCKS=true.

const wait = (ms = 350) => new Promise((resolve) => setTimeout(resolve, ms));
const copy = (value) => JSON.parse(JSON.stringify(value));

const matrix = (rows) =>
  rows.map(([id, name, status, pastFeature, evidence, reason]) => ({
    feature_id: id,
    feature_name: name,
    status,
    past_feature: pastFeature,
    evidence,
    reason,
    evidence_verified: Boolean(evidence),
    llm_status: status,
  }));

const report = {
  proposal_id: 1,
  proposal_status: 'analyzed',
  analysis_id: 7,
  created_at: '2026-12-01T10:24:00+05:00',
  score: 47.5,
  band: 'warning',
  no_similar_project: false,
  closest_project_id: '12',
  similar_idea_in_batch: true,
  idea_profile: {
    summary:
      'A mobile app that detects common dental diseases from periapical X-rays and explains the result in Urdu.',
    problem:
      'Patients in Karachi wait weeks for a dentist and cannot understand X-ray reports written in English.',
    objectives: [
      'Detect caries and periapical lesions from X-ray images',
      'Explain each result in simple Urdu by voice',
    ],
    target_users: ['dental patients', 'small clinics'],
    method: 'A convolutional neural network trained on labelled periapical X-rays.',
    data: 'Public periapical X-ray dataset plus images from one partner clinic',
    technologies: ['Flutter', 'Python', 'PyTorch', 'FastAPI'],
    constraints: ['No GPU in the group; free Colab GPU time only'],
    keywords: ['dental', 'x-ray', 'deep learning', 'urdu'],
    features: [
      {
        name: 'X-ray dental disease detection',
        description: 'Finds caries and lesions in an uploaded X-ray.',
        source: 'idea',
        is_generic: false,
      },
      {
        name: 'Urdu voice explanation',
        description: 'Reads the result aloud in Urdu.',
        source: 'idea',
        is_generic: false,
      },
      {
        name: 'Patient history',
        description: 'Keeps earlier scans and results.',
        source: 'form',
        is_generic: false,
      },
      {
        name: 'Clinic appointment booking',
        description: 'Books a visit at a nearby clinic.',
        source: 'form',
        is_generic: false,
      },
      {
        name: 'Login and profile',
        description: 'Patient account.',
        source: 'form',
        is_generic: true,
      },
    ],
  },
  similar_projects: [
    {
      rank: 1,
      past_project_id: 12,
      title: 'ToothScan AI',
      cosine: 0.78,
      score: 47.5,
      band: 'warning',
      compared: true,
      score_breakdown: {
        dimensions: { problem: 0.68, features: 0.38, method: 0.55, data: 1.0, users_domain: 0.5 },
        weights_used: { problem: 0.3, features: 0.35, method: 0.15, data: 0.1, users_domain: 0.1 },
      },
      feature_matrix: matrix([
        [
          'F1',
          'X-ray dental disease detection',
          'matched',
          'Caries detection from X-rays',
          'detects dental caries from periapical radiographs',
          'Both detect dental disease in periapical X-rays.',
        ],
        [
          'F2',
          'Urdu voice explanation',
          'not_mentioned',
          '',
          '',
          'The abstract does not mention voice output or Urdu.',
        ],
        [
          'F3',
          'Patient history',
          'partial',
          'Scan records',
          'stores previous scans',
          'Stores scans but not results over time.',
        ],
        [
          'F4',
          'Clinic appointment booking',
          'not_mentioned',
          '',
          '',
          'Booking is not described in the abstract.',
        ],
      ]),
    },
    {
      rank: 2,
      past_project_id: 31,
      title: 'CareBridge',
      cosine: 0.64,
      score: 31.2,
      band: 'safe',
      compared: true,
      score_breakdown: {
        dimensions: { problem: 0.35, features: 0.25, method: null, data: 0.5, users_domain: 0.5 },
        weights_used: { problem: 0.353, features: 0.412, data: 0.118, users_domain: 0.118 },
      },
      feature_matrix: matrix([
        [
          'F1',
          'X-ray dental disease detection',
          'not_mentioned',
          '',
          '',
          'CareBridge does not analyse images.',
        ],
        ['F2', 'Urdu voice explanation', 'not_mentioned', '', '', 'No voice output is described.'],
        [
          'F3',
          'Patient history',
          'partial',
          'Health records',
          'keeps patient health records',
          'General health records, not dental scans.',
        ],
        [
          'F4',
          'Clinic appointment booking',
          'partial',
          'Doctor booking',
          'book appointments with doctors',
          'Books general doctors, not dental clinics.',
        ],
      ]),
    },
    {
      rank: 3,
      past_project_id: 8,
      title: 'SkinSense',
      cosine: 0.58,
      score: 22.8,
      band: 'safe',
      compared: true,
      score_breakdown: {
        dimensions: { problem: 0.2, features: 0.0, method: 0.6, data: 0.0, users_domain: 0.5 },
        weights_used: { problem: 0.3, features: 0.35, method: 0.15, data: 0.1, users_domain: 0.1 },
      },
      feature_matrix: matrix([
        [
          'F1',
          'X-ray dental disease detection',
          'not_mentioned',
          '',
          '',
          'Analyses skin photos, not dental X-rays.',
        ],
        ['F2', 'Urdu voice explanation', 'not_mentioned', '', '', 'Not described.'],
        ['F3', 'Patient history', 'not_mentioned', '', '', 'Not described.'],
        ['F4', 'Clinic appointment booking', 'not_mentioned', '', '', 'Not described.'],
      ]),
    },
    {
      rank: 4,
      past_project_id: 40,
      title: 'MediTrack',
      cosine: 0.52,
      score: null,
      band: null,
      compared: false,
      score_breakdown: {},
      feature_matrix: [],
    },
    {
      rank: 5,
      past_project_id: 19,
      title: 'ClinicFlow',
      cosine: 0.49,
      score: null,
      band: null,
      compared: false,
      score_breakdown: {},
      feature_matrix: [],
    },
  ],
  classification: {
    primary_category: 'E-Health',
    secondary_category: 'Artificial Intelligence and Big Data',
    category_reason: 'An AI tool whose main purpose is diagnosing dental disease.',
    sdgs: [
      { number: 3, reason: 'Earlier and cheaper dental diagnosis improves health.' },
      { number: 9, reason: 'Brings AI image analysis into small clinics.' },
    ],
    student_choice_note: '',
  },
  quota_warnings: [
    {
      kind: 'category',
      name: 'E-Health',
      accepted: 12,
      limit: 15,
      level: 'nearly_full',
      message: 'E-Health: 12 of 15 accepted, 3 places left. Consider a backup idea.',
    },
  ],
  suggestions: [],
};

let suggestions = [
  {
    id: 1,
    kind: 'new_feature',
    title: 'Treatment cost estimate for Karachi clinics',
    description:
      'After a disease is detected, show the usual treatment cost range at nearby clinics. A small table of local prices feeds a simple estimate.',
    reason: 'ToothScan AI and CareBridge detect or book, but give no cost guidance.',
    related_feature: null,
    difficulty: 'easy',
    resources: ['Survey of local clinic prices'],
    risk: 'Prices change often, so the table must be easy to update.',
    source: 'ai',
    shown: true,
    overlaps_with: null,
    status: 'accepted',
    modified_text: null,
    decided_at: '2026-12-01T10:40:00+05:00',
  },
  {
    id: 2,
    kind: 'differentiate',
    title: 'Detect gum disease, not only caries',
    description:
      'Extend detection to periodontal bone loss, which shows clearly on periapical X-rays. Train a second head on the same images.',
    reason: 'ToothScan AI covers caries only.',
    related_feature: 'X-ray dental disease detection',
    difficulty: 'hard',
    resources: ['Public periodontal X-ray dataset', 'PyTorch'],
    risk: 'Needs labelled bone-loss images; labelling takes time.',
    source: 'ai',
    shown: true,
    overlaps_with: null,
    status: 'pending',
    modified_text: null,
    decided_at: null,
  },
  {
    id: 3,
    kind: 'strengthen',
    title: 'Urdu voice with dental terms explained',
    description:
      'Make the Urdu explanation the centre of the app: plain-word glossary for dental terms and a slower voice for older patients.',
    reason: 'No compared project offers any Urdu or voice output.',
    related_feature: 'Urdu voice explanation',
    difficulty: 'medium',
    resources: ['Google Cloud Text-to-Speech (Urdu)'],
    risk: 'Correct medical Urdu wording needs a dentist to review it.',
    source: 'ai',
    shown: true,
    overlaps_with: null,
    status: 'pending',
    modified_text: null,
    decided_at: null,
  },
  {
    id: 4,
    kind: 'new_feature',
    title: 'Image quality check before analysis',
    description:
      'Warn the patient when an X-ray photo is blurred or cropped and ask for a better one before running the model.',
    reason: 'Bad phone photos of X-rays would make any detection unreliable.',
    related_feature: null,
    difficulty: 'medium',
    resources: ['OpenCV'],
    risk: 'Thresholds need tuning on real phone photos.',
    source: 'ai',
    shown: true,
    overlaps_with: null,
    status: 'rejected',
    modified_text: null,
    decided_at: '2026-12-01T10:41:00+05:00',
  },
];

const reviewAI = {
  proposal_id: 1,
  proposal_status: 'submitted',
  analysis_id: 7,
  score: 47.5,
  band: 'warning',
  closest_project: 'ToothScan AI',
  no_similar_project: false,
  recommendation: {
    label: 'accept_with_modifications',
    text: 'Accept with Modifications',
    reasons: [
      "Partly similar to the past project 'ToothScan AI' (similarity 48/100). The distinctive features should be strengthened.",
      "Possible duplicate of another proposal in this batch: 'Dental X-ray Assistant' (group Team B, status submitted, cosine 0.87). The committee should compare both proposals.",
    ],
    notes: ['E-Health: 12 of 15 accepted, 3 places left. Consider a backup idea.'],
  },
  same_batch: [
    {
      proposal_id: 9,
      title: 'Dental X-ray Assistant',
      group_name: 'Team B',
      status: 'submitted',
      cosine: 0.87,
      possible_duplicate: true,
    },
    {
      proposal_id: 14,
      title: 'Clinic Queue Manager',
      group_name: 'Team F',
      status: 'analyzed',
      cosine: 0.72,
      possible_duplicate: false,
    },
  ],
  quota_warnings: report.quota_warnings,
  defense_questions: [
    {
      topic: 'originality',
      question:
        'ToothScan AI already detects caries from periapical X-rays. What will your detection do that it does not?',
      listen_for:
        'A concrete difference such as gum disease, Urdu explanation or cost guidance, not only a new interface.',
      based_on: 'Matched feature with ToothScan AI: X-ray detection',
    },
    {
      topic: 'data',
      question:
        'Where will you get labelled periapical X-rays, and how many images per disease do you need?',
      listen_for:
        'A named public dataset or a signed clinic agreement, and a realistic number per class.',
      based_on: 'Data: public dataset plus one partner clinic',
    },
    {
      topic: 'technical',
      question:
        'How will the app tell the patient that a photo of an X-ray is too blurred to analyse?',
      listen_for:
        'A quality check before the model runs, with a clear message to retake the photo.',
      based_on: 'Method: CNN on phone photos of X-rays',
    },
    {
      topic: 'feasibility',
      question:
        'You have no GPU. How long will training take on free Colab time, and what is your fallback?',
      listen_for:
        'A rough training time, transfer learning from a pretrained model, and a smaller model as backup.',
      based_on: 'Constraint: free Colab GPU only',
    },
    {
      topic: 'evaluation',
      question: 'Which numbers will show that the detection works, and who checks the labels?',
      listen_for:
        'Precision and recall per disease on a held-out set, and a dentist reviewing a sample.',
      based_on: 'Objective: detect caries and periapical lesions',
    },
    {
      topic: 'scope',
      question:
        'Another group in this batch proposes a dental X-ray assistant. How is yours different?',
      listen_for:
        'Clear differences in users, features or data; ideally Urdu voice and cost guidance.',
      based_on: 'Same-batch match: Dental X-ray Assistant (cosine 0.87)',
    },
  ],
  defense_generated_at: '2026-12-01T11:02:00+05:00',
};

let versions = [
  {
    id: 3,
    type: 'proposal',
    version: 1,
    format: 'docx',
    file_name: 'SmileCheck_v1.docx',
    size_bytes: 412000,
    created_at: '2026-12-01T10:55:00+05:00',
  },
  {
    id: 4,
    type: 'proposal',
    version: 1,
    format: 'pdf',
    file_name: 'SmileCheck_v1.pdf',
    size_bytes: 655000,
    created_at: '2026-12-01T10:55:00+05:00',
  },
];

const jobs = {};

export async function getReport() {
  await wait();
  return { ...copy(report), suggestions: copy(suggestions) };
}

export async function listSuggestions() {
  await wait(200);
  return copy(suggestions);
}

export async function decideSuggestion(_proposalId, suggestionId, status, modifiedText) {
  await wait(250);
  suggestions = suggestions.map((s) =>
    s.id === suggestionId
      ? {
          ...s,
          status,
          modified_text: status === 'modified' ? modifiedText : null,
          decided_at: status === 'pending' ? null : new Date().toISOString(),
        }
      : s,
  );
  return copy(suggestions.find((s) => s.id === suggestionId));
}

export async function startGeneration() {
  await wait(300);
  const id = 100 + Object.keys(jobs).length;
  jobs[id] = { calls: 0 };
  return { job_id: id, status: 'queued', proposal_id: 1 };
}

export async function getJob(jobId) {
  await wait(200);
  const job = jobs[jobId] || { calls: 99 };
  job.calls += 1;
  if (job.calls < 4) {
    return {
      id: jobId,
      type: 'generate_proposal',
      status: job.calls < 2 ? 'queued' : 'running',
      progress: 0,
      result: null,
      error: null,
    };
  }
  if (!job.done) {
    job.done = true;
    const next = Math.max(...versions.map((v) => v.version)) + 1;
    const now = new Date().toISOString();
    versions = [
      {
        id: 10 + next * 2,
        type: 'proposal',
        version: next,
        format: 'docx',
        file_name: `SmileCheck_v${next}.docx`,
        size_bytes: 418000,
        created_at: now,
      },
      {
        id: 11 + next * 2,
        type: 'proposal',
        version: next,
        format: 'pdf',
        file_name: `SmileCheck_v${next}.pdf`,
        size_bytes: 661000,
        created_at: now,
      },
      ...versions,
    ];
  }
  return {
    id: jobId,
    type: 'generate_proposal',
    status: 'done',
    progress: 100,
    error: null,
    result: {
      version: Math.max(...versions.map((v) => v.version)),
      formats: ['docx', 'pdf'],
      notes: [],
    },
  };
}

export async function listProposalVersions() {
  await wait(200);
  return copy(versions);
}

export async function getReviewAI() {
  await wait();
  return copy(reviewAI);
}

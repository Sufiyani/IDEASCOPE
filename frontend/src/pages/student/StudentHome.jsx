// Student home: where the group stands in the proposal process, what to do next, the
// similarity score (once analysed), the group and the newest notifications.
import { useEffect, useState } from 'react';
import { Link as RouterLink, useNavigate } from 'react-router-dom';
import {
  Alert,
  Avatar,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Link,
  Typography,
} from '@mui/material';
import { useTheme } from '@mui/material/styles';
import AssessmentOutlined from '@mui/icons-material/AssessmentOutlined';
import NotificationsNoneOutlined from '@mui/icons-material/NotificationsNoneOutlined';
import { useAuth } from '../../auth/AuthContext';
import useMyProposal from '../../hooks/useMyProposal';
import { getReport } from '../../api/reports';
import { getNotifications } from '../../api/notifications';
import { BandChip } from '../../components/report/ReportParts';
import { BAND } from '../../components/report/labels';
import { initials } from '../../components/Sidebar';
import { TOKENS } from '../../theme';

const STEPS = ['Group', 'Idea', 'Report', 'Final Scope', 'Proposal', 'Submitted', 'Decision'];

// Next step per situation: [active step (0–6, 7 = all done), heading, text, main button,
// second button]. Buttons are [label, address].
const OPEN_IDEA = ['Open My idea', '/idea'];
const OPEN_PROPOSAL = ['Open Proposal', '/proposal'];
const NEXT = {
  no_group: [
    0,
    'Create or join a group',
    'Create a group and add your members by roll number, or give your roll number to your group leader.',
    ['Open My group', '/group'],
  ],
  no_proposal: [
    1,
    'Describe your idea',
    'Fill in the idea form or upload your report, then press Analyze.',
    OPEN_IDEA,
  ],
  draft: [1, 'Finish your idea', 'Complete your idea and press Analyze.', OPEN_IDEA],
  analyzing: [
    2,
    'Your idea is being analysed',
    'This takes a minute or two. The report opens by itself when it is ready.',
    ['Open report', '/report'],
  ],
  analyzed: [
    2,
    'Your readiness report is ready',
    'Read how your idea compares with past projects, then pick the AI suggestions you want to keep.',
    ['Open report', '/report'],
    ['See suggestions', '/suggestions'],
  ],
  scope_confirmed: [
    4,
    'Generate your proposal',
    'Your Final Scope is saved. Generate the SSUET proposal from it.',
    OPEN_PROPOSAL,
    ['See Final Scope', '/final-scope'],
  ],
  generating: [
    4,
    'Your proposal is being generated',
    'This takes about two minutes. You can leave this page.',
    OPEN_PROPOSAL,
  ],
  generated: [
    4,
    'Check and submit your proposal',
    'Download the generated proposal, check it, then submit it to the FYP committee.',
    OPEN_PROPOSAL,
  ],
  submitted: [
    6,
    'Your proposal is with the FYP committee',
    'You will get a notification when the committee decides.',
    OPEN_PROPOSAL,
  ],
  accepted: [
    7,
    'Your proposal was accepted',
    'Your approved scope is saved in the Project Record.',
    OPEN_PROPOSAL,
  ],
  accepted_with_modifications: [
    7,
    'Accepted with modifications',
    'Read the committee notes and make the changes they ask for.',
    OPEN_PROPOSAL,
  ],
  major_revision: [
    3,
    'Major revision needed',
    'Read the committee notes, update your Final Scope and generate a new proposal.',
    ['Open Final Scope', '/final-scope'],
    ['Committee notes', '/proposal'],
  ],
  disapproved: [
    1,
    'Your proposal was not approved',
    'Talk to your supervisor and start a new idea.',
    OPEN_IDEA,
  ],
};
// statuses that have a readiness report to show
const HAS_REPORT = new Set([
  'analyzed',
  'scope_confirmed',
  'generating',
  'generated',
  'submitted',
  'accepted',
  'accepted_with_modifications',
  'major_revision',
]);
const AVATAR_COLOURS = [
  ['#E0E3FF', '#3730A3'],
  ['#FCE7F3', '#9D174D'],
  ['#DCFCE7', '#166534'],
  ['#FEF3C7', '#92400E'],
];

const greeting = () => {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 17) return 'Good afternoon';
  return 'Good evening';
};

const ago = (iso) => {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 172800) return 'Yesterday';
  return new Date(iso).toLocaleDateString();
};

function Progress({ step }) {
  return (
    <Card component="section" aria-label="Progress">
      <CardContent sx={{ display: 'grid', gap: 1.5 }}>
        <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(7, minmax(0, 1fr))', gap: 0.75 }}>
          {STEPS.map((label, i) => (
            <Box
              key={label}
              sx={{
                height: 6,
                borderRadius: 3,
                bgcolor: i < step ? 'primary.main' : i === step ? '#A5ACFF' : '#ECECF3',
              }}
            />
          ))}
        </Box>
        <Box
          sx={{
            gridTemplateColumns: 'repeat(7, minmax(0, 1fr))',
            gap: 0.75,
            display: { xs: 'none', sm: 'grid' },
          }}
        >
          {STEPS.map((label, i) => (
            <Typography
              key={label}
              sx={{
                fontSize: '0.75rem',
                color: i < step ? 'primary.dark' : i === step ? 'text.primary' : '#6B6D7C',
                fontWeight: i < step ? 600 : i === step ? 700 : 400,
              }}
            >
              {label}
              {i < step ? ' ✓' : ''}
            </Typography>
          ))}
        </Box>
        <Typography
          sx={{ display: { xs: 'block', sm: 'none' }, fontSize: '0.8125rem', fontWeight: 600 }}
        >
          {step >= STEPS.length ? 'All steps done' : `Now: ${STEPS[step]}`}
        </Typography>
      </CardContent>
    </Card>
  );
}

function NextStep({ next }) {
  const navigate = useNavigate();
  const [, heading, text, main, second] = next;
  return (
    <Card component="section" sx={{ gridColumn: { md: 'span 2' } }}>
      <CardContent sx={{ display: 'flex', gap: 2.25, alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <Box
          sx={{
            width: 48,
            height: 48,
            borderRadius: '14px',
            bgcolor: TOKENS.INDIGO_TINT,
            color: 'primary.main',
            display: 'grid',
            placeItems: 'center',
            flex: 'none',
          }}
        >
          <AssessmentOutlined />
        </Box>
        <Box sx={{ flex: '1 1 260px', display: 'grid', gap: 1 }}>
          <Typography sx={{ fontSize: '0.8125rem', fontWeight: 600, color: 'primary.main' }}>
            Next step
          </Typography>
          <Typography component="h2" variant="h6" sx={{ fontSize: '1.3125rem' }}>
            {heading}
          </Typography>
          <Typography sx={{ fontSize: '0.9375rem', lineHeight: 1.55, color: 'text.secondary' }}>
            {text}
          </Typography>
          <Box sx={{ display: 'flex', gap: 1.25, flexWrap: 'wrap', mt: 0.75 }}>
            <Button variant="contained" onClick={() => navigate(main[1])}>
              {main[0]}
            </Button>
            {second && (
              <Button variant="outlined" onClick={() => navigate(second[1])}>
                {second[0]}
              </Button>
            )}
          </Box>
        </Box>
      </CardContent>
    </Card>
  );
}

function Similarity({ report }) {
  const theme = useTheme();
  const closest = report.similar_projects.find(
    (p) => String(p.past_project_id) === String(report.closest_project_id),
  );
  const rows = closest?.feature_matrix || [];
  const overlap = rows.filter((r) => r.status !== 'not_mentioned').length;
  const colour = theme.palette[BAND[report.band]?.color || 'primary'].main;
  return (
    <Card component="section">
      <CardContent sx={{ display: 'grid', gap: 1.5 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography sx={{ fontSize: '0.875rem', fontWeight: 600, color: 'text.secondary' }}>
            Similarity score
          </Typography>
          <BandChip band={report.band} />
        </Box>
        <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75 }}>
          <Typography
            sx={{ fontSize: '2.75rem', fontWeight: 700, letterSpacing: '-0.04em', lineHeight: 1 }}
          >
            {Math.round(report.score)}
          </Typography>
          <Typography sx={{ fontSize: '0.9375rem', color: '#6B6D7C' }}>/ 100</Typography>
        </Box>
        <Box sx={{ height: 6, borderRadius: 3, bgcolor: '#ECECF3' }}>
          <Box
            sx={{
              width: `${Math.max(0, Math.min(100, report.score))}%`,
              height: 6,
              borderRadius: 3,
              bgcolor: colour,
            }}
          />
        </Box>
        <Typography sx={{ fontSize: '0.8125rem', lineHeight: 1.5, color: 'text.secondary' }}>
          Lower is better.
          {report.no_similar_project && ' No closely related past project was found.'}
          {!report.no_similar_project && closest && ` Closest: ${closest.title}`}
          {!report.no_similar_project &&
            closest &&
            rows.length > 0 &&
            `, ${overlap} of ${rows.length} of your features already or partly built there`}
          {!report.no_similar_project && closest && '.'}
        </Typography>
      </CardContent>
    </Card>
  );
}

function Team({ group }) {
  return (
    <Card component="section">
      <CardContent sx={{ display: 'grid', gap: 1.5 }}>
        <Typography component="h2" sx={{ fontSize: '1rem', fontWeight: 700 }}>
          {group.name}
        </Typography>
        <Box sx={{ display: 'grid', gap: 1.25 }}>
          {group.members.map((m, i) => {
            const [bg, fg] = AVATAR_COLOURS[i % AVATAR_COLOURS.length];
            return (
              <Box key={m.user_id} sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
                <Avatar
                  sx={{
                    width: 30,
                    height: 30,
                    fontSize: '0.75rem',
                    fontWeight: 700,
                    bgcolor: bg,
                    color: fg,
                  }}
                >
                  {initials(m.full_name)}
                </Avatar>
                <Typography noWrap sx={{ fontSize: '0.875rem', minWidth: 0 }}>
                  {m.full_name}
                </Typography>
                {m.user_id === group.leader_id && (
                  <Typography sx={{ ml: 'auto', fontSize: '0.75rem', color: '#6B6D7C' }}>
                    Leader
                  </Typography>
                )}
              </Box>
            );
          })}
        </Box>
        <Link
          component={RouterLink}
          to="/group"
          sx={{ fontSize: '0.875rem', fontWeight: 600 }}
          underline="hover"
        >
          Manage group →
        </Link>
      </CardContent>
    </Card>
  );
}

function Updates({ items }) {
  const navigate = useNavigate();
  return (
    <Card component="section" sx={{ gridColumn: { md: 'span 2' } }}>
      <CardContent sx={{ display: 'grid', gap: 1.5 }}>
        <Typography component="h2" sx={{ fontSize: '1rem', fontWeight: 700 }}>
          Recent updates
        </Typography>
        {items === null && <CircularProgress size={20} />}
        {items?.length === 0 && (
          <Typography sx={{ fontSize: '0.875rem', color: 'text.secondary' }}>
            No updates yet.
          </Typography>
        )}
        {items?.slice(0, 4).map((n) => (
          <Box
            key={n.id}
            onClick={n.link ? () => navigate(n.link) : undefined}
            sx={{
              display: 'flex',
              gap: 1.5,
              alignItems: 'center',
              fontSize: '0.875rem',
              cursor: n.link ? 'pointer' : 'default',
            }}
          >
            <Box
              sx={{
                width: 32,
                height: 32,
                borderRadius: '10px',
                bgcolor: n.read_at ? '#F4F4F8' : TOKENS.INDIGO_TINT,
                color: n.read_at ? 'text.secondary' : 'primary.main',
                display: 'grid',
                placeItems: 'center',
                flex: 'none',
              }}
            >
              <NotificationsNoneOutlined sx={{ fontSize: '1.0625rem' }} />
            </Box>
            <Box sx={{ flex: 1, minWidth: 0 }}>
              <Typography sx={{ fontSize: '0.875rem', fontWeight: n.read_at ? 400 : 600 }}>
                {n.title}
              </Typography>
            </Box>
            <Typography sx={{ fontSize: '0.8125rem', color: '#6B6D7C', flex: 'none' }}>
              {ago(n.created_at)}
            </Typography>
          </Box>
        ))}
      </CardContent>
    </Card>
  );
}

export default function StudentHome() {
  const { user } = useAuth();
  const { group, proposal, state } = useMyProposal();
  const [report, setReport] = useState(null);
  const [updates, setUpdates] = useState(null);

  useEffect(() => {
    getNotifications()
      .then((d) => setUpdates(d.items))
      .catch(() => setUpdates([]));
  }, []);
  useEffect(() => {
    setReport(null);
    if (!proposal || !HAS_REPORT.has(proposal.status)) return;
    getReport(proposal.id)
      .then(setReport)
      .catch(() => setReport(null));
  }, [proposal]);

  const key = state === 'ready' ? proposal.status : state;
  const next = NEXT[key] || NEXT.no_proposal;
  const step = next[0];
  const stepText = step >= 7 ? 'all steps done' : `step ${step + 1} of 7`;
  let subtitle = 'You are not in a group yet.';
  if (proposal) subtitle = `${proposal.title} · ${stepText}`;
  else if (group) subtitle = `${group.name} · Batch ${group.batch} · ${stepText}`;

  return (
    <Box sx={{ display: 'grid', gap: 2.75 }}>
      <Box>
        <Typography variant="h4" component="h1" sx={{ fontSize: '1.75rem' }}>
          {greeting()}, {user.full_name.split(' ')[0]}
        </Typography>
        {state !== 'loading' && state !== 'error' && (
          <Typography sx={{ mt: 0.75, fontSize: '0.9375rem', color: 'text.secondary' }}>
            {subtitle}
          </Typography>
        )}
      </Box>

      {state === 'loading' && <CircularProgress />}
      {state === 'error' && <Alert severity="error">Your progress could not be loaded.</Alert>}

      {state !== 'loading' && state !== 'error' && (
        <>
          <Progress step={step} />
          <Box
            sx={{
              display: 'grid',
              gap: 2.25,
              gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: 'repeat(3, minmax(0, 1fr))' },
              alignItems: 'start',
            }}
          >
            <NextStep next={next} />
            {report ? <Similarity report={report} /> : group && <Team group={group} />}
            {report && group && <Team group={group} />}
            <Updates items={updates} />
          </Box>
        </>
      )}
    </Box>
  );
}

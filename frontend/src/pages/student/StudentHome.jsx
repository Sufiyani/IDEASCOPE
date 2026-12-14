// Student home: where the group stands in the proposal process and what to do next.
import { useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Step,
  StepLabel,
  Stepper,
  Typography,
} from '@mui/material';
import { useAuth } from '../../auth/AuthContext';
import useMyProposal from '../../hooks/useMyProposal';

const STEPS = [
  'Group',
  'Idea',
  'Readiness Report',
  'Final Scope',
  'Proposal',
  'Submitted',
  'Decision',
];

// proposal status → [active step, next action text, route]
const NEXT = {
  draft: [1, 'Complete your idea and press Analyze.', '/idea'],
  analyzing: [2, 'Your idea is being analysed. The report opens by itself.', '/report'],
  analyzed: [2, 'Read the Readiness Report and decide on the suggested features.', '/report'],
  scope_confirmed: [4, 'Generate your SSUET proposal.', '/proposal'],
  generating: [4, 'Your proposal is being generated.', '/proposal'],
  generated: [4, 'Check the generated proposal and submit it.', '/proposal'],
  submitted: [6, 'Your proposal is with the FYP committee.', '/proposal'],
  accepted: [7, 'Your proposal was accepted.', '/proposal'],
  accepted_with_modifications: [
    7,
    'Accepted with modifications. See the committee notes.',
    '/proposal',
  ],
  major_revision: [
    3,
    'Major revision: update your Final Scope and generate a new proposal.',
    '/final-scope',
  ],
  disapproved: [
    1,
    'Your proposal was not approved. Talk to your supervisor and start a new idea.',
    '/idea',
  ],
};

export default function StudentHome() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { group, proposal, state } = useMyProposal();

  let step = 0;
  let next = ['Create a group, or give your roll number to your group leader.', '/group'];
  if (state === 'no_proposal') {
    step = 1;
    next = ['Describe your idea and press Analyze.', '/idea'];
  } else if (state === 'ready') {
    const [s, text, to] = NEXT[proposal.status] || [1, 'Open your idea.', '/idea'];
    step = s;
    next = [text, to];
  }

  return (
    <Box sx={{ display: 'grid', gap: 2, maxWidth: 960 }}>
      <Box>
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          Welcome, {user.full_name.split(' ')[0]}
        </Typography>
        <Typography variant="body2" color="text.secondary">
          {group ? `Group: ${group.name} · Batch ${group.batch}` : 'You are not in a group yet.'}
        </Typography>
      </Box>

      {state === 'loading' && <CircularProgress />}
      {state === 'error' && <Alert severity="error">Your progress could not be loaded.</Alert>}

      {state !== 'loading' && state !== 'error' && (
        <>
          <Card>
            <CardContent sx={{ overflowX: 'auto' }}>
              <Stepper activeStep={step} alternativeLabel sx={{ minWidth: 640 }}>
                {STEPS.map((label) => (
                  <Step key={label}>
                    <StepLabel>{label}</StepLabel>
                  </Step>
                ))}
              </Stepper>
            </CardContent>
          </Card>
          <Card>
            <CardContent sx={{ display: 'grid', gap: 1.5 }}>
              <Typography variant="overline" color="secondary" sx={{ fontWeight: 600 }}>
                Next step
              </Typography>
              <Typography variant="h6" sx={{ fontWeight: 600 }}>
                {next[0]}
              </Typography>
              {proposal && (
                <Typography variant="body2" color="text.secondary">
                  Proposal: {proposal.title}
                </Typography>
              )}
              <Box>
                <Button variant="contained" onClick={() => navigate(next[1])}>
                  Continue
                </Button>
              </Box>
            </CardContent>
          </Card>
        </>
      )}
    </Box>
  );
}

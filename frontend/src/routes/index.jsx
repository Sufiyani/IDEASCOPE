// All pages and their addresses. Pages after login sit inside the dashboard frame;
// /admin/* pages are only for admins, the others for students (home works for both).
import { createBrowserRouter, Link as RouterLink, useNavigate, useParams } from 'react-router-dom';
import { Alert, Box, Button, CircularProgress } from '@mui/material';
import ProtectedRoute from '../auth/ProtectedRoute';
import RoleGuard from '../auth/RoleGuard';
import { useAuth } from '../auth/AuthContext';
import useMyProposal from '../hooks/useMyProposal';
import ComingSoon from '../components/ComingSoon';
import DashboardFrame from '../pages/layout/DashboardFrame';
import Login from '../pages/auth/Login';
import ChangePassword from '../pages/auth/ChangePassword';
import StudentHome from '../pages/student/StudentHome';
import AdminHome from '../pages/admin/AdminHome';
import ReadinessReport from '../pages/student/ReadinessReport';
import Suggestions from '../pages/student/Suggestions';
import GenerateProposal from '../pages/student/GenerateProposal';
import ReviewAIPanel from '../pages/admin/ReviewAIPanel';
import UserManagement from '../pages/admin/UserManagement';
import CreateJoinGroup from '../pages/student/CreateJoinGroup';
import IdeaUpload from '../pages/student/IdeaUpload';
import FinalScope from '../pages/student/FinalScope';
import NotFound from '../pages/common/NotFound';
import Privacy from '../pages/common/Privacy';

function Home() {
  const { isAdmin } = useAuth();
  return isAdmin ? <AdminHome /> : <StudentHome />;
}

/** Runs `children(proposal)` once the student's current proposal is known. */
function WithMyProposal({ children }) {
  const { proposal, state } = useMyProposal();
  if (state === 'loading') return <CircularProgress />;
  if (state === 'error') return <Alert severity="error">Your proposal could not be loaded.</Alert>;
  if (state === 'no_group') {
    return (
      <Alert
        severity="info"
        action={
          <Button component={RouterLink} to="/group">
            Open
          </Button>
        }
      >
        Join or create a group first.
      </Alert>
    );
  }
  if (state === 'no_proposal') {
    return (
      <Alert
        severity="info"
        action={
          <Button component={RouterLink} to="/idea">
            Open
          </Button>
        }
      >
        Describe your idea and press Analyze first.
      </Alert>
    );
  }
  return children(proposal);
}

function ReportPage() {
  const navigate = useNavigate();
  return (
    <WithMyProposal>
      {(p) => (
        <ReadinessReport proposalId={p.id} onOpenSuggestions={() => navigate('/suggestions')} />
      )}
    </WithMyProposal>
  );
}

function SuggestionsPage() {
  const navigate = useNavigate();
  return (
    <WithMyProposal>
      {(p) => <Suggestions proposalId={p.id} onContinue={() => navigate('/final-scope')} />}
    </WithMyProposal>
  );
}

function ProposalPage() {
  return (
    <WithMyProposal>
      {(p) => <GenerateProposal proposalId={p.id} proposalStatus={p.status} />}
    </WithMyProposal>
  );
}

function ReviewAIPage() {
  const { proposalId } = useParams();
  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <ReviewAIPanel proposalId={Number(proposalId)} />
    </Box>
  );
}

const soon = (title, what) => <ComingSoon title={title} what={what} />;

const router = createBrowserRouter([
  { path: '/login', element: <Login /> },
  { path: '/privacy', element: <Privacy /> },
  {
    element: <ProtectedRoute />,
    children: [
      { path: '/change-password', element: <ChangePassword /> },
      {
        element: <DashboardFrame />,
        children: [
          { path: '/', element: <Home /> },
          {
            element: <RoleGuard role="student" />,
            children: [
              { path: '/group', element: <CreateJoinGroup /> },
              { path: '/idea', element: <IdeaUpload /> },
              { path: '/report', element: <ReportPage /> },
              { path: '/suggestions', element: <SuggestionsPage /> },
              { path: '/final-scope', element: <FinalScope /> },
              { path: '/proposal', element: <ProposalPage /> },
            ],
          },
          {
            path: '/admin',
            element: <RoleGuard role="admin" />,
            children: [
              {
                path: 'projects',
                element: soon('Past projects', 'Browse and correct the knowledge base.'),
              },
              { path: 'import', element: soon('Excel upload', 'Upload the abstracts of a batch.') },
              { path: 'review', element: soon('Review', 'The list of submitted proposals.') },
              { path: 'review/:proposalId', element: <ReviewAIPage /> },
              { path: 'quotas', element: soon('Quotas', 'Limits per category and SDG.') },
              {
                path: 'settings',
                element: soon(
                  'Settings',
                  'Academic year, group size, duplicate threshold, milestones.',
                ),
              },
              { path: 'users', element: <UserManagement /> },
            ],
          },
          { path: '*', element: <NotFound /> },
        ],
      },
    ],
  },
]);

export default router;

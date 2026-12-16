// Generate the complete SSUET proposal from the Final Scope, follow the job, download versions.
// Owner: Member 1. Data: POST /proposals/{id}/generate, GET /jobs/{id} (Member 2),
// GET /proposals/{id}/documents and /documents/{id}/download (Member 3, Final part).
//
// Props: proposalId; proposalStatus (from the proposal) to know whether generation is allowed.
import { HIDE_ON_PHONE, PHONE_ONLY } from '../../components/FormFields';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import DescriptionOutlinedIcon from '@mui/icons-material/DescriptionOutlined';
import PictureAsPdfOutlinedIcon from '@mui/icons-material/PictureAsPdfOutlined';
import {
  downloadDocument,
  errorCode,
  getJob,
  listProposalVersions,
  startGeneration,
} from '../../api/reports';
import { formatDate } from '../../components/report/labels';

const CAN_GENERATE = ['scope_confirmed', 'generated', 'major_revision'];
const POLL_MS = 2000;
// why generating is not possible right now (other stages: the Final Scope is missing)
const LOCKED_TEXT = {
  submitted: 'The proposal is submitted. It stays locked until the committee decides.',
  accepted: 'The committee accepted the proposal.',
  accepted_with_modifications:
    'The committee accepted the proposal with modifications (see below).',
  disapproved: 'The committee did not approve this proposal (see below).',
};
const START_ERRORS = {
  final_scope_not_confirmed: 'Confirm your Final Scope first. The proposal is written from it.',
  generation_running: 'A proposal is already being generated. It appears below when it is ready.',
  only_group_members_generate: 'Only members of the group can generate its proposal.',
};
const WHAT_IS_MADE = [
  'All sections of the SSUET proposal form, written from your Final Scope',
  'Literature review that cites only real past SSUET projects',
  'Use case, architecture and workflow diagrams',
  "Gantt chart and a task table with each member's responsibility",
  'Word file and PDF, saved as a new version each time',
];

function groupVersions(docs) {
  const byVersion = new Map();
  docs.forEach((d) => {
    const entry = byVersion.get(d.version) || {
      version: d.version,
      created_at: d.created_at,
      files: {},
    };
    entry.files[d.format] = d;
    byVersion.set(d.version, entry);
  });
  return [...byVersion.values()].sort((a, b) => b.version - a.version);
}

export default function GenerateProposal({ proposalId, proposalStatus, onGenerated, footer }) {
  const [versions, setVersions] = useState([]);
  const [job, setJob] = useState(null); // { id, status, result, error }
  const [message, setMessage] = useState(null); // { severity, text }
  const timer = useRef(null);

  const loadVersions = useCallback(() => {
    listProposalVersions(proposalId)
      .then((docs) => setVersions(groupVersions(docs)))
      .catch(() => setVersions([]));
  }, [proposalId]);
  useEffect(() => {
    loadVersions();
  }, [loadVersions]);
  useEffect(() => () => clearTimeout(timer.current), []);

  const follow = useCallback(
    (jobId) => {
      getJob(jobId)
        .then((j) => {
          setJob(j);
          if (j.status === 'done') {
            loadVersions();
            onGenerated?.();
            const notes = j.result?.notes || [];
            setMessage({
              severity: notes.length ? 'warning' : 'success',
              text: notes.length
                ? `Version ${j.result.version} is ready. Please check: ${notes.join('; ')}.`
                : `Version ${j.result.version} is ready.`,
            });
          } else if (j.status === 'failed') {
            setMessage({
              severity: 'error',
              text: 'The proposal could not be generated. Please try again; if it fails again, tell your admin.',
            });
          } else {
            timer.current = setTimeout(() => follow(jobId), POLL_MS);
          }
        })
        .catch(() => {
          timer.current = setTimeout(() => follow(jobId), POLL_MS * 2);
        });
    },
    [loadVersions, onGenerated],
  );

  const generate = () => {
    setMessage(null);
    startGeneration(proposalId)
      .then(({ job_id: jobId, status }) => {
        setJob({ id: jobId, status });
        follow(jobId);
      })
      .catch((e) => {
        const code = errorCode(e);
        setMessage({
          severity: code === 'generation_running' ? 'info' : 'error',
          text: START_ERRORS[code] || 'Generation could not start. Please try again.',
        });
      });
  };

  const download = (file) => {
    downloadDocument(file.id, file.file_name)
      .then((ok) => {
        if (!ok)
          setMessage({
            severity: 'info',
            text: 'Sample data: there is no real file to download in preview mode.',
          });
      })
      .catch(() => setMessage({ severity: 'error', text: 'The file could not be downloaded.' }));
  };

  const running = job && ['queued', 'running'].includes(job.status);
  const allowed = CAN_GENERATE.includes(proposalStatus);
  return (
    <Stack spacing={2}>
      <Box>
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          Proposal
        </Typography>
        <Typography variant="body2" color="text.secondary">
          The system writes the complete SSUET proposal from your Final Scope. You do not fill any
          field by hand.
        </Typography>
      </Box>

      <Card>
        <CardContent sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1.5 }}>
          <Typography variant="h6" sx={{ fontSize: '1rem', fontWeight: 600 }}>
            What is generated
          </Typography>
          <Box component="ul" sx={{ m: 0, pl: 2.5, display: 'grid', gap: 0.5 }}>
            {WHAT_IS_MADE.map((line) => (
              <Typography component="li" variant="body2" key={line}>
                {line}
              </Typography>
            ))}
          </Box>
          {!allowed && !running && (
            <Alert severity="info">
              {LOCKED_TEXT[proposalStatus] ||
                'Confirm your Final Scope first. Then you can generate the proposal here.'}
            </Alert>
          )}
          {running && (
            <Box>
              <Typography variant="body2" sx={{ mb: 1 }}>
                {job.status === 'queued'
                  ? 'Waiting to start…'
                  : 'Writing your proposal, drawing diagrams and the Gantt chart…'}{' '}
                This takes one to three minutes.
              </Typography>
              <LinearProgress color="secondary" />
            </Box>
          )}
          {message && (
            <Alert severity={message.severity} onClose={() => setMessage(null)}>
              {message.text}
            </Alert>
          )}
          <Box>
            <Button
              variant="contained"
              size="large"
              disabled={!allowed || running}
              onClick={generate}
            >
              {versions.length ? 'Generate a new version' : 'Generate proposal'}
            </Button>
          </Box>
        </CardContent>
      </Card>

      <Card>
        <CardContent sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1 }}>
          <Typography variant="h6" sx={{ fontSize: '1rem', fontWeight: 600 }}>
            Versions
          </Typography>
          {versions.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              No proposal generated yet.
            </Typography>
          ) : (
            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Version</TableCell>
                    <TableCell sx={HIDE_ON_PHONE}>Made</TableCell>
                    <TableCell align="right">Download</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {versions.map((v, i) => (
                    <TableRow key={v.version}>
                      <TableCell>
                        <Stack sx={{ alignItems: 'center' }} direction="row" spacing={1}>
                          <span>v{v.version}</span>
                          {i === 0 && <Chip size="small" color="primary" label="Latest" />}
                        </Stack>
                        <Typography variant="caption" color="text.secondary" sx={PHONE_ONLY}>
                          {formatDate(v.created_at)}
                        </Typography>
                      </TableCell>
                      <TableCell sx={HIDE_ON_PHONE}>{formatDate(v.created_at)}</TableCell>
                      <TableCell align="right">
                        <Stack sx={{ justifyContent: 'flex-end' }} direction="row" spacing={1}>
                          {v.files.docx && (
                            <Button
                              size="small"
                              variant="outlined"
                              startIcon={<DescriptionOutlinedIcon />}
                              onClick={() => download(v.files.docx)}
                            >
                              Word
                            </Button>
                          )}
                          {v.files.pdf && (
                            <Button
                              size="small"
                              variant="outlined"
                              startIcon={<PictureAsPdfOutlinedIcon />}
                              onClick={() => download(v.files.pdf)}
                            >
                              PDF
                            </Button>
                          )}
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
          <Typography variant="caption" color="text.secondary">
            Submit the latest version from the proposal page when your group is happy with it.
          </Typography>
        </CardContent>
      </Card>
      {footer}
    </Stack>
  );
}

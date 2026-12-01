// AI panel of the admin review page (Agent 2): recommendation with reasons, same-batch
// duplicates, live quota status and suggested defense questions. Admins only.
// Owner: Member 1. Data: GET /review/proposals/{id}/ai.
// Member 3's review page places it: <ReviewAIPanel proposalId={id} />
import { useCallback, useEffect, useState } from 'react';
import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ContentCopyIcon from '@mui/icons-material/ContentCopy';
import { getReviewAI } from '../../api/reports';
import { BandChip, QuotaAlerts, ScoreRing } from '../../components/report/ReportParts';
import { RECOMMENDATION, formatDate } from '../../components/report/labels';

const TOPIC = {
  originality: 'Originality',
  technical: 'Technical',
  data: 'Data',
  feasibility: 'Feasibility',
  evaluation: 'Evaluation',
  scope: 'Scope',
};

function Block({ title, action, children }) {
  return (
    <Card>
      <CardContent sx={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr)', gap: 1.5 }}>
        <Stack
          sx={{ justifyContent: 'space-between', alignItems: 'center' }}
          direction="row"
          spacing={1}
        >
          <Typography variant="h6" sx={{ fontSize: 16, fontWeight: 600 }}>
            {title}
          </Typography>
          {action}
        </Stack>
        {children}
      </CardContent>
    </Card>
  );
}

function DefenseQuestions({ questions, generatedAt }) {
  const [copied, setCopied] = useState(false);
  const copyAll = () => {
    const text = questions
      .map((q, i) => `${i + 1}. ${q.question}\n   Good answer: ${q.listen_for}`)
      .join('\n\n');
    navigator.clipboard
      ?.writeText(text)
      .then(() => {
        setCopied(true);
        setTimeout(() => setCopied(false), 1800);
      })
      .catch(() => {});
  };
  return (
    <Block
      title="Suggested defense questions"
      action={
        questions.length > 0 && (
          <Button size="small" startIcon={<ContentCopyIcon />} onClick={copyAll}>
            {copied ? 'Copied' : 'Copy all'}
          </Button>
        )
      }
    >
      {questions.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          Questions appear after the group generates its proposal.
        </Typography>
      ) : (
        <Box>
          {questions.map((q, i) => (
            <Accordion
              key={q.question}
              disableGutters
              defaultExpanded={i === 0}
              variant="outlined"
              sx={{ '&:before': { display: 'none' } }}
            >
              <AccordionSummary expandIcon={<ExpandMoreIcon />}>
                <Stack sx={{ alignItems: 'flex-start' }} direction="row" spacing={1.5}>
                  <Chip
                    size="small"
                    label={TOPIC[q.topic] || q.topic}
                    variant="outlined"
                    sx={{ flex: 'none', mt: '1px' }}
                  />
                  <Typography variant="body2" sx={{ fontWeight: 500 }}>
                    {q.question}
                  </Typography>
                </Stack>
              </AccordionSummary>
              <AccordionDetails sx={{ display: 'grid', gap: 0.75, pt: 0 }}>
                <Typography variant="body2">
                  <b>A good answer:</b> {q.listen_for}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Based on: {q.based_on}
                </Typography>
              </AccordionDetails>
            </Accordion>
          ))}
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
            Written by AI on {formatDate(generatedAt)}. The committee asks its own questions too;
            students never see these.
          </Typography>
        </Box>
      )}
    </Block>
  );
}

export default function ReviewAIPanel({ proposalId }) {
  const [data, setData] = useState(null);
  const [state, setState] = useState('loading');

  const load = useCallback(() => {
    setState('loading');
    getReviewAI(proposalId)
      .then((d) => {
        setData(d);
        setState('ready');
      })
      .catch(() => setState('error'));
  }, [proposalId]);
  useEffect(() => {
    load();
  }, [load]);

  if (state === 'loading')
    return (
      <Box sx={{ display: 'grid', placeItems: 'center', py: 6 }}>
        <CircularProgress />
      </Box>
    );
  if (state === 'error') {
    return (
      <Alert
        severity="error"
        action={
          <Button color="inherit" onClick={load}>
            Try again
          </Button>
        }
      >
        The AI review could not be loaded.
      </Alert>
    );
  }

  const rec = data.recommendation;
  return (
    <Stack spacing={2}>
      <Block
        title="System recommendation"
        action={
          <Chip
            color={RECOMMENDATION[rec.label]?.color || 'default'}
            label={rec.text}
            sx={{ fontWeight: 600 }}
          />
        }
      >
        <Box component="ul" sx={{ m: 0, pl: 2.5, display: 'grid', gap: 0.75 }}>
          {rec.reasons.map((r) => (
            <Typography component="li" variant="body2" key={r}>
              {r}
            </Typography>
          ))}
        </Box>
        {rec.notes.length > 0 && (
          <Box
            component="ul"
            sx={{ m: 0, pl: 2.5, display: 'grid', gap: 0.5, color: 'text.secondary' }}
          >
            {rec.notes.map((n) => (
              <Typography component="li" variant="body2" key={n}>
                {n}
              </Typography>
            ))}
          </Box>
        )}
        <Typography variant="caption" color="text.secondary">
          A recommendation only. The committee makes the decision.
        </Typography>
      </Block>

      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', md: '280px minmax(0, 1fr)' },
          alignItems: 'start',
        }}
      >
        <Block title="Similarity" action={<BandChip band={data.band} />}>
          <Stack sx={{ alignItems: 'center' }} direction="row" spacing={2}>
            <ScoreRing score={data.score} band={data.band} size={88} />
            <Typography variant="body2">
              {data.no_similar_project ? (
                'No closely related past project.'
              ) : (
                <>
                  Closest past project: <b>{data.closest_project}</b>
                </>
              )}
            </Typography>
          </Stack>
        </Block>

        <Block title="Similar ideas in this batch">
          {data.same_batch.length === 0 ? (
            <Typography variant="body2" color="text.secondary">
              No other group this year has a similar idea.
            </Typography>
          ) : (
            <TableContainer>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Proposal</TableCell>
                    <TableCell>Group</TableCell>
                    <TableCell>Status</TableCell>
                    <TableCell align="right">Closeness</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {data.same_batch.map((m) => (
                    <TableRow key={m.proposal_id}>
                      <TableCell sx={{ fontWeight: 500 }}>{m.title}</TableCell>
                      <TableCell>{m.group_name}</TableCell>
                      <TableCell>{m.status}</TableCell>
                      <TableCell align="right">
                        <Stack
                          sx={{ justifyContent: 'flex-end', alignItems: 'center' }}
                          direction="row"
                          spacing={1}
                        >
                          <span style={{ fontVariantNumeric: 'tabular-nums' }}>
                            {m.cosine.toFixed(2)}
                          </span>
                          {m.possible_duplicate && (
                            <Chip size="small" color="error" label="Possible duplicate" />
                          )}
                        </Stack>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </Block>
      </Box>

      {data.quota_warnings.length > 0 && (
        <Block title="Quota for this proposal's category and SDGs">
          <QuotaAlerts warnings={data.quota_warnings} />
        </Block>
      )}

      <DefenseQuestions
        questions={data.defense_questions}
        generatedAt={data.defense_generated_at}
      />
    </Stack>
  );
}

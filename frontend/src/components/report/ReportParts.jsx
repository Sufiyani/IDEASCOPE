// Small building blocks of the Readiness Report and the admin AI panel. Owner: Member 1.
import { useState } from 'react';
import {
  Alert,
  Box,
  Chip,
  Collapse,
  IconButton,
  LinearProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Tooltip,
  Typography,
} from '@mui/material';
import { useTheme } from '@mui/material/styles';
import KeyboardArrowDownIcon from '@mui/icons-material/KeyboardArrowDown';
import KeyboardArrowUpIcon from '@mui/icons-material/KeyboardArrowUp';
import { BAND, DIMENSIONS, MATCH } from './labels';

export function BandChip({ band, size = 'small' }) {
  const info = BAND[band];
  if (!info) return null;
  return <Chip size={size} color={info.color} label={info.label} sx={{ fontWeight: 600 }} />;
}

/** Score out of 100 as a ring, coloured by risk band. */
export function ScoreRing({ score, band, size = 104 }) {
  const theme = useTheme();
  const colour = theme.palette[BAND[band]?.color || 'primary'].main;
  const r = 42;
  const length = 2 * Math.PI * r;
  const filled = (Math.max(0, Math.min(100, score)) / 100) * length;
  return (
    <Box sx={{ position: 'relative', width: size, height: size, flex: 'none' }}>
      <svg
        viewBox="0 0 100 100"
        width={size}
        height={size}
        role="img"
        aria-label={`Similarity ${score} of 100`}
      >
        <circle cx="50" cy="50" r={r} fill="none" stroke={theme.palette.divider} strokeWidth="10" />
        <circle
          cx="50"
          cy="50"
          r={r}
          fill="none"
          stroke={colour}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={`${filled} ${length}`}
          transform="rotate(-90 50 50)"
        />
      </svg>
      <Box sx={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center' }}>
        <Typography
          sx={{ fontWeight: 700, fontSize: size / 4, fontVariantNumeric: 'tabular-nums' }}
        >
          {Math.round(score)}
        </Typography>
      </Box>
    </Box>
  );
}

/** The score's five dimensions (0–1); a missing one is shown as not measured. */
export function DimensionBars({ dimensions = {} }) {
  return (
    <Stack spacing={1}>
      {DIMENSIONS.map(([key, label]) => {
        const value = dimensions[key];
        return (
          <Box
            key={key}
            sx={{
              display: 'grid',
              gridTemplateColumns: '150px 1fr 44px',
              gap: 1.5,
              alignItems: 'center',
            }}
          >
            <Typography variant="body2" color="text.secondary">
              {label}
            </Typography>
            {value == null ? (
              <Typography variant="caption" color="text.secondary">
                not in the abstract
              </Typography>
            ) : (
              <LinearProgress
                variant="determinate"
                value={value * 100}
                color="secondary"
                sx={{ height: 6, borderRadius: 3 }}
              />
            )}
            <Typography
              variant="body2"
              sx={{ textAlign: 'right', fontVariantNumeric: 'tabular-nums' }}
            >
              {value == null ? '–' : value.toFixed(2)}
            </Typography>
          </Box>
        );
      })}
    </Stack>
  );
}

export function MatchChip({ status }) {
  const info = MATCH[status] || MATCH.not_mentioned;
  return (
    <Chip
      size="small"
      color={info.color}
      variant={status === 'not_mentioned' ? 'outlined' : 'filled'}
      label={info.label}
    />
  );
}

/** Each student feature against one past project, with the abstract's own words as evidence. */
export function FeatureMatrix({ rows }) {
  return (
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>Your feature</TableCell>
          <TableCell>In this project?</TableCell>
          <TableCell>Evidence from the abstract</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row.feature_id}>
            <TableCell sx={{ fontWeight: 500 }}>{row.feature_name}</TableCell>
            <TableCell>
              <MatchChip status={row.status} />
            </TableCell>
            <TableCell>
              {row.evidence ? (
                <Typography variant="body2" sx={{ fontStyle: 'italic' }}>
                  "{row.evidence}"
                </Typography>
              ) : null}
              <Typography variant="caption" color="text.secondary">
                {row.reason}
              </Typography>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

function SimilarRow({ project, defaultOpen }) {
  const [open, setOpen] = useState(defaultOpen);
  const canOpen = project.compared && project.feature_matrix.length > 0;
  return (
    <>
      <TableRow hover sx={{ '& > td': { borderBottom: open ? 0 : undefined } }}>
        <TableCell padding="checkbox">
          {canOpen && (
            <IconButton
              size="small"
              aria-label={open ? 'Hide features' : 'Show features'}
              onClick={() => setOpen(!open)}
            >
              {open ? <KeyboardArrowUpIcon /> : <KeyboardArrowDownIcon />}
            </IconButton>
          )}
        </TableCell>
        <TableCell sx={{ fontWeight: 600 }}>{project.title}</TableCell>
        <TableCell sx={{ fontVariantNumeric: 'tabular-nums' }}>
          {project.compared ? (
            <Stack sx={{ alignItems: 'center' }} direction="row" spacing={1}>
              <span>{project.score.toFixed(1)}</span>
              <BandChip band={project.band} />
            </Stack>
          ) : (
            <Tooltip title="Only the closest projects are compared feature by feature">
              <Typography variant="body2" color="text.secondary">
                not compared
              </Typography>
            </Tooltip>
          )}
        </TableCell>
        <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
          <Stack useFlexGap sx={{ flexWrap: 'wrap' }} direction="row" spacing={0.5}>
            {project.feature_matrix
              .filter((m) => m.status !== 'not_mentioned')
              .map((m) => (
                <MatchChip key={m.feature_id} status={m.status} />
              ))}
          </Stack>
        </TableCell>
      </TableRow>
      {canOpen && (
        <TableRow>
          <TableCell colSpan={4} sx={{ py: 0 }}>
            <Collapse in={open} unmountOnExit>
              <Box sx={{ py: 1.5, overflowX: 'auto' }}>
                <FeatureMatrix rows={project.feature_matrix} />
              </Box>
            </Collapse>
          </TableCell>
        </TableRow>
      )}
    </>
  );
}

export function SimilarProjectsTable({ projects }) {
  return (
    <TableContainer>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell padding="checkbox" />
            <TableCell>Past project</TableCell>
            <TableCell>Similarity</TableCell>
            <TableCell sx={{ display: { xs: 'none', sm: 'table-cell' } }}>
              Your features it has
            </TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {projects.map((p, i) => (
            <SimilarRow key={p.past_project_id ?? i} project={p} defaultOpen={i === 0} />
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

export function QuotaAlerts({ warnings }) {
  if (!warnings?.length) return null;
  return (
    <Stack spacing={1}>
      {warnings.map((w) => (
        <Alert key={`${w.kind}-${w.name}`} severity={w.level === 'full' ? 'error' : 'warning'}>
          {w.message}
        </Alert>
      ))}
    </Stack>
  );
}

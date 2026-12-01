// Display names and colours for AI results. Owner: Member 1.
// Colours are MUI palette names: status colours only, never page colours.

export const BAND = {
  safe: { label: 'Safe', color: 'success' },
  warning: { label: 'Warning', color: 'warning' },
  high_risk: { label: 'High risk', color: 'error' },
};

export const MATCH = {
  matched: { label: 'Already built', color: 'error' },
  partial: { label: 'Partly built', color: 'warning' },
  not_mentioned: { label: 'Not found', color: 'default' },
};

export const DIMENSIONS = [
  ['problem', 'Problem and objectives'],
  ['features', 'Core features'],
  ['method', 'Method'],
  ['data', 'Data'],
  ['users_domain', 'Users and domain'],
];

export const SUGGESTION_KIND = {
  new_feature: 'New feature',
  differentiate: 'Make it different',
  strengthen: 'Strengthen',
};

export const DECISION = {
  accepted: { label: 'Accepted', color: 'success' },
  rejected: { label: 'Rejected', color: 'default' },
  modified: { label: 'Modified', color: 'info' },
  pending: { label: 'Not decided', color: 'default' },
};

export const RECOMMENDATION = {
  accept: { color: 'success' },
  accept_with_modifications: { color: 'warning' },
  major_revision: { color: 'error' },
};

export const SDG_NAMES = {
  1: 'No Poverty',
  2: 'Zero Hunger',
  3: 'Good Health and Well-Being',
  4: 'Quality Education',
  5: 'Gender Equality',
  6: 'Clean Water and Sanitation',
  7: 'Affordable and Clean Energy',
  8: 'Decent Work and Economic Growth',
  9: 'Industry, Innovation and Infrastructure',
  10: 'Reduce Inequalities',
  11: 'Sustainable Cities and Communities',
  12: 'Responsible Consumption and Production',
  13: 'Climate Action',
  14: 'Life Below Water',
  15: 'Life On Land',
  16: 'Peace, Justice and Strong Institutions',
  17: 'Partnerships for the Goals',
};

export const formatDate = (iso) =>
  iso ? new Date(iso).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '';

/** Lets a long chip label wrap inside narrow cards instead of being cut off. */
export const WRAP_CHIP = {
  maxWidth: '100%',
  height: 'auto',
  '& .MuiChip-label': { whiteSpace: 'normal', py: 0.5 },
};

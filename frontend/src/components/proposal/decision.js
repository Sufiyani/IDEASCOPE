// Labels and colours for proposal stages and committee decisions (shared by student and admin).
export const DECISIONS = {
  accepted: { label: 'Accepted', color: 'success' },
  accepted_with_modifications: { label: 'Accepted with modifications', color: 'success' },
  major_revision: { label: 'Major revision', color: 'warning' },
  disapproved: { label: 'Disapproved', color: 'error' },
};

export const RECOMMENDATIONS = {
  accept: 'Accept',
  accept_with_modifications: 'Accept with modifications',
  major_revision: 'Major revision',
};

export const when = (iso) => (iso ? new Date(iso).toLocaleString() : '');

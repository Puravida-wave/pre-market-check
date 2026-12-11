// The answers the real server gave, for the screens' tests: each recorded answer by name, and the page opened over them. The backend's capture
// (app/backend/tests/capture) writes app/contract/real/*.json.
export { answerOf, everyRecorded, recorded, refusals, wholeMoments, type Recorded } from './recorded'
export { openOn } from './openOn'
export { changesSeen } from './replay'

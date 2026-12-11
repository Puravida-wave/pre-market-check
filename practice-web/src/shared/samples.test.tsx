import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { ButtonSample } from './ui/Button.sample'
import { DialogSample } from './ui/Dialog.sample'
import { DisclosureSample } from './ui/Disclosure.sample'
import { DraftTextSample } from './components/DraftText.sample'
import { EmptySample } from './ui/Empty.sample'
import { ErrorStateSample } from './ui/ErrorState.sample'
import { GlossedSample } from './components/Glossed.sample'
import { IconSample } from './ui/Icon.sample'
import { LabelledSample } from './components/Labelled.sample'
import { NoticeSample } from './ui/Notice.sample'
import { SkeletonSample } from './ui/Skeleton.sample'
import { SpinnerSample } from './components/Spinner.sample'
import { StartLinkSample } from './components/StartLink.sample'
import { StatePillSample } from './components/StatePill.sample'
import { StatusBadgeSample } from './components/StatusBadge.sample'
import { TermSample } from './components/Term.sample'

afterEach(cleanup)

describe('every sample of a shared component draws, so a person who copies it starts from something that works', () => {
  it('a button: the main one, a quiet one, one at work and one that is off with its reason', () => {
    render(<ButtonSample />)
    expect(screen.getByRole('button', { name: 'Approve' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Hold' }).getAttribute('aria-disabled')).toBe('true')
    expect(screen.getByText('Only the Execution trader may decide hold or trade.')).toBeTruthy()
  })
  it('a notice says its tone, and a danger one is an alert', () => {
    render(<NoticeSample />)
    expect(screen.getByRole('alert').textContent).toContain('The server refused to answer.')
  })
  it('an empty place says what it lacks', () => {
    render(<EmptySample />)
    expect(screen.getByRole('heading', { name: 'Nothing has run yet' })).toBeTruthy()
  })
  it('an error says why and offers to try again', () => {
    render(<ErrorStateSample />)
    expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy()
  })
  it('a skeleton says it is loading', () => {
    render(<SkeletonSample />)
    expect(screen.getByLabelText('Loading')).toBeTruthy()
  })
  it('a dialog is closed until its button is pressed', () => {
    render(<DialogSample />)
    expect(screen.queryByRole('heading', { name: 'Say who you are', hidden: true })).toBeNull()
  })
  it('a disclosure does not draw what it holds until it is open', () => {
    render(<DisclosureSample />)
    expect(screen.queryByText('22 files.')).toBeNull()
  })
  it('an icon, a state, a status and a spinner each come with words', () => {
    render(<><IconSample /><StatePillSample /><StatusBadgeSample /><SpinnerSample /></>)
    expect(screen.getByText('Done', { selector: 'p' })).toBeTruthy()
    expect(screen.getByText('Reading the desk.', { exact: false })).toBeTruthy()
  })
  it('a term, a glossed text and a label give the meaning of a word', () => {
    render(<><TermSample /><GlossedSample /><LabelledSample /></>)
    expect(screen.getAllByRole('button', { name: /missing evidence|discrepancy/i }).length).toBeGreaterThan(0)
  })
  it('the link to the start page points at the App without its screen', () => {
    render(<StartLinkSample />)
    expect(screen.getByRole('link', { name: 'Start' }).getAttribute('href')).toBe('http://127.0.0.1:8800/')
  })
  it('a draft is read as written, with a button for the file as it is', () => {
    render(<DraftTextSample />)
    expect(screen.getByRole('region', { name: 'The draft to the owner' })).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Show the file as written' })).toBeTruthy()
  })
})

/**
 * The Terminal panel: what the run printed to its terminal, line by line. In a recording
 * it shows the lines printed up to the frame shown, so it reads along with the playback;
 * for a live run it shows the newest lines as they are printed.
 */

import { TerminalLineKey, TerminalOutputKey, TerminalStream, ViewerEvent } from '../protocol.js';
import { formatSeconds } from '../playback/timeline-view.js';
import { SidePanel } from './panel-host.js';

/**
 * What the panel says while the shown scene holds no terminal output.
 */
export const NO_OUTPUT = 'This scene holds no terminal output. Record a run with cramera-onboard or cramera-live and what it printed appears here.';

/**
 * The escape sequences terminals colour text with, which the panel leaves out.
 */
const COLOUR_CODES = /\u001b\[[0-9;]*[A-Za-z]/g;

/**
 * @param {string} text A line as printed.
 * @returns {string} The line without terminal colour codes.
 */
export function plainText(text) {
  return text.replace(COLOUR_CODES, '');
}

/**
 * One line the run printed.
 */
export class TerminalLineEntry {
  /**
   * @param {Object} line A `TerminalLine` document.
   */
  constructor(line) {
    /**
     * The line, without colour codes.
     * @type {string}
     */
    this.text = plainText(line[TerminalLineKey.TEXT] ?? '');
    /**
     * The stream it was printed to, a `TerminalStream` value.
     * @type {string}
     */
    this.stream = line[TerminalLineKey.STREAM] ?? TerminalStream.STANDARD_OUTPUT;
    /**
     * The frame it belongs to, or null.
     * @type {number|null}
     */
    this.frame = line[TerminalLineKey.FRAME] ?? null;
  }
}

/**
 * @param {Array<TerminalLineEntry>} lines Lines in the order they were printed.
 * @param {number} frame The frame shown.
 * @returns {number} How many of the first lines were printed by that frame.
 */
export function linesPrintedBy(lines, frame) {
  let low = 0;
  let high = lines.length;
  while (low < high) {
    const middle = (low + high) >> 1;
    if ((lines[middle].frame ?? 0) <= frame) low = middle + 1;
    else high = middle;
  }
  return low;
}

export class TerminalPanel {
  /**
   * The panel.
   * @type {SidePanel}
   */
  panel;

  /**
   * The lines shown, in the order they were printed.
   * @type {Array<TerminalLineEntry>}
   */
  lines = [];

  /**
   * How many frames make one second of the shown recording, or null while the lines
   * come from a live run.
   * @type {number|null}
   */
  #framesPerSecond = null;

  /**
   * The frame shown.
   * @type {number}
   */
  #frame = 0;

  /**
   * How many lines are shown, the first ones.
   * @type {number}
   */
  #shownCount = 0;

  /**
   * What the live lines shown were, so an unchanged answer is not shown again.
   * @type {string|null}
   */
  #liveSignature = null;

  /**
   * Says where the lines come from, or that there are none.
   * @type {HTMLElement}
   */
  #note;

  /**
   * The lines.
   * @type {HTMLElement}
   */
  #list;

  /**
   * @param {Document} document The page.
   * @param {import('../core/event-bus.js').EventBus} bus The bus the shown frame is
   *   published on.
   */
  constructor(document, bus) {
    this.panel = new SidePanel('terminal', 'Terminal', document.createElement('section'));
    this.panel.element.classList.add('terminal');
    this.#note = document.createElement('p');
    this.#note.className = 'muted';
    this.#list = document.createElement('ol');
    this.#list.className = 'terminal-lines';
    this.panel.element.append(this.#note, this.#list);
    bus.subscribe(ViewerEvent.FRAME_CHANGED, (frame) => this.setFrame(frame));
    this.showLines([]);
  }

  /**
   * @param {import('../scene/scene-loader.js').LoadedScene} scene The shown scene.
   */
  show(scene) {
    this.#framesPerSecond = scene.frames.framesPerSecond;
    this.#frame = 0;
    this.#liveSignature = null;
    this.showLines((scene.terminalOutput?.[TerminalOutputKey.LINES] ?? []).map((line) => new TerminalLineEntry(line)));
  }

  /**
   * @param {Object} output The live publisher's newest lines, a `TerminalOutput`
   *   document; the same lines as before change nothing.
   */
  showLive(output) {
    const lines = (output[TerminalOutputKey.LINES] ?? []).map((line) => new TerminalLineEntry(line));
    const signature = `${output[TerminalOutputKey.LINE_COUNT] ?? lines.length} ${lines.at(-1)?.text ?? ''}`;
    if (this.#framesPerSecond === null && signature === this.#liveSignature) return;
    this.#framesPerSecond = null;
    this.#liveSignature = signature;
    this.showLines(lines);
  }

  /**
   * @param {Array<TerminalLineEntry>} lines The lines to show.
   */
  showLines(lines) {
    this.lines = lines;
    this.#note.textContent = lines.length ? this.#source() : NO_OUTPUT;
    const document = this.#list.ownerDocument;
    this.#list.replaceChildren(...lines.map((line) => {
      const entry = document.createElement('li');
      entry.className = 'terminal-line';
      entry.dataset.stream = line.stream;
      entry.textContent = line.text;
      if (line.frame !== null && this.#framesPerSecond) entry.title = formatSeconds(line.frame / this.#framesPerSecond);
      return entry;
    }));
    this.#shownCount = lines.length;
    this.setFrame(this.#frame);
  }

  /**
   * In a recording, show the lines printed by the frame shown and bring the last of
   * them into view; a live run shows every line it was sent.
   * @param {number} frame The frame shown.
   */
  setFrame(frame) {
    this.#frame = frame;
    const count = this.#framesPerSecond === null ? this.lines.length : linesPrintedBy(this.lines, frame);
    const entries = this.#list.children;
    for (let position = Math.min(count, this.#shownCount); position < Math.max(count, this.#shownCount); position += 1) {
      entries[position].hidden = position >= count;
    }
    this.#shownCount = count;
    if (count) entries[count - 1].scrollIntoView?.({ block: 'nearest' });
  }

  /**
   * @returns {number} How many lines are shown.
   */
  get shownCount() {
    return this.#shownCount;
  }

  /**
   * @returns {string} Where the lines shown come from.
   */
  #source() {
    if (this.#framesPerSecond === null) return 'The newest lines the live run printed to its terminal.';
    return 'What the run printed to its terminal, up to the moment shown.';
  }
}

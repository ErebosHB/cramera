import { test } from 'node:test';
import assert from 'node:assert/strict';

import { EventBus } from '../../src/cramera/web/core/event-bus.js';
import { linesPrintedBy, NO_OUTPUT, plainText, TerminalLineEntry, TerminalPanel } from '../../src/cramera/web/panels/terminal-panel.js';
import { TerminalLineKey, TerminalOutputKey, TerminalStream, ViewerEvent } from '../../src/cramera/web/protocol.js';
import { FakeDocument } from './support/fake-document.mjs';

/**
 * A recording's terminal: the demo starts before the first frame, RoboKudo warns at
 * frame 10 and the robot speaks at frame 30.
 */
const OUTPUT = Object.freeze({
  [TerminalOutputKey.LINE_COUNT]: 3,
  [TerminalOutputKey.LINES]: [
    { [TerminalLineKey.TEXT]: 'Starting the demo', [TerminalLineKey.STREAM]: TerminalStream.STANDARD_OUTPUT, [TerminalLineKey.TIME]: 1.0, [TerminalLineKey.FRAME]: 0 },
    { [TerminalLineKey.TEXT]: '\u001b[33mWARNING\u001b[0m no person seen', [TerminalLineKey.STREAM]: TerminalStream.STANDARD_ERROR, [TerminalLineKey.TIME]: 2.0, [TerminalLineKey.FRAME]: 10 },
    { [TerminalLineKey.TEXT]: 'Robot: Please follow me', [TerminalLineKey.STREAM]: TerminalStream.STANDARD_OUTPUT, [TerminalLineKey.TIME]: 4.0, [TerminalLineKey.FRAME]: 30 },
  ],
});

/**
 * @param {Object|null} terminalOutput The scene's terminal output.
 * @returns {Object} A loaded scene of 10 frames a second.
 */
const scene = (terminalOutput) => ({ description: {}, terminalOutput, frames: { framesPerSecond: 10 } });

function openPanel() {
  const bus = new EventBus();
  const panel = new TerminalPanel(new FakeDocument(), bus);
  return { bus, panel, root: panel.panel.element };
}

const shownTexts = (root) => root.findAll((element) => element.className === 'terminal-line' && !element.hidden).map((element) => element.textContent);

// %% lines

test('a line is shown without its colour codes', () => {
  assert.equal(plainText('\u001b[33mWARNING\u001b[0m no person seen'), 'WARNING no person seen');
});

test('the lines printed by a frame are the ones placed on it or before it', () => {
  const lines = OUTPUT[TerminalOutputKey.LINES].map((line) => new TerminalLineEntry(line));
  assert.equal(linesPrintedBy(lines, 0), 1);
  assert.equal(linesPrintedBy(lines, 29), 2);
  assert.equal(linesPrintedBy(lines, 30), 3);
});

// %% recording

test('a scene without terminal output says how to record one', () => {
  const { panel, root } = openPanel();
  panel.show(scene(null));
  assert.deepEqual(shownTexts(root), []);
  assert.ok(root.findAll((element) => element.textContent === NO_OUTPUT).length);
});

test('the playback shows the lines printed up to the frame shown', () => {
  const { bus, panel, root } = openPanel();
  panel.show(scene(OUTPUT));
  assert.deepEqual(shownTexts(root), ['Starting the demo']);
  bus.publish(ViewerEvent.FRAME_CHANGED, 12);
  assert.deepEqual(shownTexts(root), ['Starting the demo', 'WARNING no person seen']);
  bus.publish(ViewerEvent.FRAME_CHANGED, 40);
  assert.equal(panel.shownCount, OUTPUT[TerminalOutputKey.LINES].length);
  bus.publish(ViewerEvent.FRAME_CHANGED, 5);
  assert.deepEqual(shownTexts(root), ['Starting the demo']);
});

test('a line keeps the stream it was printed to', () => {
  const { bus, panel, root } = openPanel();
  panel.show(scene(OUTPUT));
  bus.publish(ViewerEvent.FRAME_CHANGED, 40);
  const streams = root.findAll((element) => element.className === 'terminal-line').map((element) => element.dataset.stream);
  assert.deepEqual(streams, OUTPUT[TerminalOutputKey.LINES].map((line) => line[TerminalLineKey.STREAM]));
});

// %% live

test('a live run shows every line it was sent, whatever the frame', () => {
  const { bus, panel, root } = openPanel();
  panel.showLive(OUTPUT);
  bus.publish(ViewerEvent.FRAME_CHANGED, 0);
  assert.equal(shownTexts(root).length, OUTPUT[TerminalOutputKey.LINES].length);
});

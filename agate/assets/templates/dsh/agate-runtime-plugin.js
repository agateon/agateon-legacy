/**
 * Agateon v0.9.0 Native DSH Cordis Control-Plane Plugin Bridge (TAG0054).
 *
 * Bridges a DSH Cordis runtime context (`ctx`) to the Agateon v0.9.0 Control-Plane
 * (`agate-rt.py` / local HTTP API), exposing Task status, WorkUnit dispatch, and
 * Human Attention Queue inspection without duplicating state-machine logic in JS.
 */
'use strict';

const { execFile } = require('child_process');

const name = 'agateon-runtime-control-plane';

function apply(ctx, config = {}) {
  const pythonBin = config.pythonExecutable || 'python3';
  const agateRtScript = config.agateRtScript || 'agate/scripts/agate-rt.py';
  const runtimeDir = config.runtimeDir || '.agate-runtime';

  function invokeAgateRt(args) {
    return new Promise((resolve, reject) => {
      execFile(
        pythonBin,
        [agateRtScript, '--runtime-dir', runtimeDir, ...args],
        { encoding: 'utf8', timeout: 60000 },
        (err, stdout, stderr) => {
          try {
            const payload = JSON.parse((stdout || stderr || '{}').trim());
            if (err && !payload.ok) {
              return reject(new Error(payload.error || err.message));
            }
            return resolve(payload);
          } catch (parseErr) {
            return reject(err || parseErr);
          }
        }
      );
    });
  }

  ctx.provide('agateonRuntime');
  ctx.agateonRuntime = {
    getTaskStatus(taskId) {
      return invokeAgateRt(['status', '--task-id', String(taskId)]);
    },
    verifyWorkUnit(wuId) {
      return invokeAgateRt(['verify', '--wu-id', String(wuId)]);
    },
    resumeWorkUnit(wuId) {
      return invokeAgateRt(['resume', '--wu-id', String(wuId)]);
    },
  };
}

module.exports = { name, apply };

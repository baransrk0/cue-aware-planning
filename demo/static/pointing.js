// Which object does a hand point at, or a person look at? Works in the flat camera picture: a straight line in the room is also a straight line in the
// picture, so an object that is pointed at lies on the finger's line, however far away it is. All positions are in pixels.

const sub = (a, b) => ({ x: a.x - b.x, y: a.y - b.y, z: (a.z ?? 0) - (b.z ?? 0) });
const len = (v) => Math.hypot(v.x, v.y, v.z ?? 0);
const angle3 = (u, v) => (Math.acos(Math.min(1, Math.max(-1, (u.x * v.x + u.y * v.y + u.z * v.z) / (len(u) * len(v) || 1)))) * 180) / Math.PI;

/** Index finger straight and reaching further than the other fingers. `world` holds the 21 hand points in metres. */
export function isPointing(world) {
  const wrist = world[0], reach = (i) => len(sub(world[i], wrist));
  const straight = angle3(sub(world[6], world[5]), sub(world[8], world[6])) < 40;
  return straight && reach(8) > 1.3 * Math.max(reach(12), reach(16), reach(20));
}

/** Line from the knuckle through the tip of the index finger, or null if the finger points at the camera and its direction cannot be seen. */
export function fingerRay(landmarks, w, h) {
  const at = (i) => ({ x: landmarks[i].x * w, y: landmarks[i].y * h });
  const from = at(5), tip = at(8), palm = Math.hypot(at(0).x - at(9).x, at(0).y - at(9).y);
  const d = { x: tip.x - from.x, y: tip.y - from.y }, n = Math.hypot(d.x, d.y);
  return n < 0.3 * palm || n < 8 ? null : { x: tip.x, y: tip.y, dx: d.x / n, dy: d.y / n };
}

/** Line from between the eyes to where the person looks, or null when that is at the camera. `m` is MediaPipe's 4x4 matrix of the head, column by
 *  column, and `eyes` its eyeLook... scores (0 to 1). People turn head and eyes together, and the matrix shows too little of a nod, so the head alone
 *  misses most looks at a table. The weights are degrees, fitted on photos with known head angles and on rendered faces that move only their eyes. */
export function gazeRay(m, eyes, from, w, h) {
  const deg = Math.PI / 180, turn = (v) => Math.asin(Math.min(1, Math.max(-1, v))) / deg, limit = (a) => Math.min(85, Math.max(-85, a)) * deg;
  const across = (eyes.eyeLookOutLeft + eyes.eyeLookInRight - eyes.eyeLookInLeft - eyes.eyeLookOutRight) / 2;  // their left is the picture's right
  const below = (eyes.eyeLookDownLeft + eyes.eyeLookDownRight - eyes.eyeLookUpLeft - eyes.eyeLookUpRight) / 2;
  const right = limit(1.35 * turn(m[8]) + 35 * across), down = limit(1.7 * turn(-m[9]) + 45 * below + 5);
  const dx = Math.sin(right) * Math.cos(down), dy = Math.sin(down), n = Math.hypot(dx, dy);
  return n < Math.sin(18 * deg) ? null : { x: from.x * w, y: from.y * h, dx: dx / n, dy: dy / n };
}

/** The object nearest to the line, or null if none is close to it or two are about equally close. */
export function target(ray, objects, w, cone = 20, margin = 5) {
  const hits = objects.map((o) => {
    const vx = o.x - ray.x, vy = o.y - ray.y, dist = Math.hypot(vx, vy);
    const off = (Math.acos(Math.min(1, Math.max(-1, (vx * ray.dx + vy * ray.dy) / (dist || 1)))) * 180) / Math.PI;
    return { name: o.name, off: dist < 0.05 * w ? 0 : off, dist };
  }).filter((o) => o.off <= cone).sort((a, b) => a.off - b.off || a.dist - b.dist);
  if (!hits.length) return null;
  if (hits[1] && hits[1].off - hits[0].off < margin && !(hits[0].off === 0 && hits[1].off > 0)) return null;
  return hits[0].name;
}

/** Remembers the last seconds of pointing and says what was pointed at during a request. */
export class Memory {
  constructor(keep = 20000) { this.keep = keep; this.seen = []; }
  add(t, name) {
    this.seen.push({ t, name });
    while (this.seen.length && this.seen[0].t < t - this.keep) this.seen.shift();
  }
  /** Needs 0.4 s on one object, and 60% of all the time spent on any object that is not in `skip`. */
  best(from, to, skip = []) {
    const time = new Map(); let all = 0;
    for (let i = 1; i < this.seen.length; i++) {
      const a = this.seen[i - 1], b = this.seen[i];
      if (a.t < from || b.t > to || !a.name || skip.includes(a.name) || b.t - a.t > 1200) continue;
      time.set(a.name, (time.get(a.name) ?? 0) + b.t - a.t);
      all += b.t - a.t;
    }
    const [name, ms] = [...time].sort((a, b) => b[1] - a[1])[0] ?? [null, 0];
    return ms >= 400 && ms >= 0.6 * all ? name : null;
  }
}

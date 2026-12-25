/* Connects the scroll story to the 3D scene in scene3d.js.
   story.js sends one state per frame: which set and which beat camera to show, how the person feels,
   how many metres fit across the stage, and where on the stage the camera target sits. The story also runs the clock, so nothing moves
   while the stage is off screen or when reduced motion is on. */
window.V2Scene = (() => {
  const scene = window.MedBillScene3D, canvas = document.getElementById('scene');
  const api = { ready: false, set() {}, resize() {}, render() {} };
  const fail = (why) => { // the page keeps its plain warm background and every paper still works
    canvas.remove(); console.info('3D scene not shown:', why);
    window.__v2SceneFailed = String(why);
  };
  let state = null, last = null;
  api.set = (s) => { state = s; };
  api.resize = () => scene.resize();
  api.render = (now, still) => {
    if (!api.ready || !state) return;
    const beat = Math.min(2, Math.floor(state.beat));
    scene.setLens(state);
    scene.setStory(state);
    scene.setBeat(beat, state.beat - beat, true);
    const dt = still || last === null ? 0 : Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    scene.step(dt);
  };
  scene.init(canvas, {
    glb: 'models/hayden_quaternius_casual.glb',
    manual: true,
    onfail: fail,
    onready() { api.ready = true; if (api.onready) api.onready(); }
  });
  return api;
})();

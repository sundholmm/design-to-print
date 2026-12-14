# Engineering lessons for functional 3D printing

Six lessons that apply to any functional part. Each one names where the workflow applies it. The gates check that the thinking was recorded. They cannot do the thinking, measure a part or show that a feature survives.

## 1. Choose print orientation while designing the part

Trace the loads during assembly, use and removal. Mark where bending creates tension and where a crack could open between layers. Compare print orientations for strength at those locations, dimensional accuracy and support access. Test the most demanding load in the intended print orientation.

**In the workflow.** The [force and orientation review](mechanics.md) runs before CAD. It needs every load case, the likely fracture, the local tensile axis and a comparison of the current pose, a tilt and a side pose. The final check compares each sliced object with its selected pose and needs a matching trial of every critical load in that pose.

## 2. Question the approach before the first design, and at every doubt

Before modeling, restate what the assembly must do. Identify which constraints are fixed and which were only assumed or came from an earlier design. Ask whether the feature is needed at all. Compare a simpler mechanism, standard hardware and a different assembly sequence. Include installation access, maintenance and the consequences of failure.

Then try to find the flaw in the idea you chose. A reviewer who argues against a good-looking idea is not obstructing it. Objections raised early cost a paragraph. Objections found by a broken part cost a print. A fix that creates another problem, growing complexity and any failure are doubts as well. Answer each one before the next revision.

**In the workflow.** Preflight holds a functional part until its [`approach` record](mechanics.md#question-the-approach) compares every kind of alternative and carries a recorded critique. At least one objection must argue for a compared alternative, and every answer says whether evidence, a change or a test settles it. The comparison, the critique and every open doubt hold the job at every stage, coupons and exploratory work included. An earlier failure of the same feature type under similar conditions, in any part, reopens the approach and must be answered as a doubt. `dtp_choices` has an `approach` stage for the decision.

## 3. Decide which functions belong together

List what sets position, carries load, allows movement and holds the assembly together. When those functions demand conflicting properties, consider separate parts or materials. Check the fit and load path of every new joint.

**In the workflow.** Every critical feature lists its `roles` among locate, carry, move and retain. A feature that must flex and also locate or carry is named at preflight as a cue to separate the jobs. When no pose is free of conflicts the review needs a split comparison with the joint, fit, load path, access and replacement of each option. A new joint is an unverified fit.

## 4. Check the entire motion

Follow each moving feature from first contact through engagement and release. A flexible arm can run out of travel at its tip before its contact point moves far enough. Check clearance, required force and recovery separately.

**In the workflow.** The design check derives travel per side at the contact point and at the free tip and needs room at both. Motion evidence covers first contact, engagement and release. A matching trial records insertion force, recovery and retention as three separate observations. Geometric clearance never stands in for any of them.

## 5. Design for clean surfaces

Identify surfaces that must look good, slide freely or seat flat. Keep support contacts and seams away from them where possible. Consider a taper, a different bed face or a split assembly. Inspect the sliced paths to confirm the intended result.

**In the workflow.** The brief names show, touch, sliding and seating faces. Each compared pose records supports, scars, seam and finish. The [layer review](layers.md) takes `show`, `touch`, `slide` and `seat` regions and reports seam starts and support contact inside them on the actual slice.

## 6. Match the test to the claim

Use a small, full-scale sample of the critical interface. Hold other variables steady when comparing alternatives. Record observations separately from possible causes. A successful assembly trial establishes fit under the tested conditions. Durability requires evidence under representative loads, cycles, temperatures and time.

**In the workflow.** A trial counts only for the same section, pose, material, process and travel. A coupon may change one variable. Failures are recorded as observed facts with hypotheses kept apart. A repeated or sustained load is covered only by a trial that records its cycles, or its hours and temperature. An arm that stays deflected when seated needs a sustained load case. A passed check states which loads are shown as fit only.

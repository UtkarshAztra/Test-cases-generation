# Meeting 2 - Transcript

- Recording: 2026-11-30, 16:37 IST, about 11 min
- Engine: local Whisper `turbo` (faster-whisper, CPU int8, VAD on). The 10:15-11:10 tail was re-run on its own clip because the full pass hallucinated a run of "A." there.
- Mixed English/Hindi (Hinglish). Hindi phrases are kept as heard, with occasional glosses in (). Speaker labels are not given (no diarization). Most lines are the Reviewer; the Developer speaks around 06:37-07:08 and 10:15.
- Gap 01:01-01:24: no speech detected (the plan doc was scrolled on screen).
- Known mis-hearings: "Q metric"/"Q-metry"/"Qmetri" = **QMetry**; "Zira"/"zero" (at 02:10) = **Jira**; "Cloud code" = **Claude Code**; "Text case" = **Test case**.

---

[00:01.68 - 00:04.98] Also they can basically go and do these steps.
[00:09.00 - 00:10.74] So that's what you have to ensure.
[00:10.74 - 00:12.12] Your steps should be very detailed.
[00:12.24 - 00:13.08] That is the main thing.
[00:15.84 - 00:18.62] And output is basically, so input here is Jira.
[00:18.62 - 00:18.86] Okay.
[00:18.86 - 00:21.12] This input will come from Jira.
[00:21.92 - 00:22.32] Okay.
[00:22.96 - 00:24.38] Output will go to Q metric.
[00:25.80 - 00:26.18] Right.
[00:26.46 - 00:27.84] Your knowledge will sit anyway.
[00:27.84 - 00:31.66] So let's say for example, for now knowledge, local folders, that is fine.
[00:31.86 - 00:32.14] Right.
[00:33.66 - 00:35.50] Land holders or whatever it is.
[00:35.50 - 00:39.06] So let's say knowledge means essentially UI documentation.
[00:39.44 - 00:39.78] Right.
[00:42.16 - 00:43.68] It could be previous test cases.
[00:44.70 - 00:48.82] Also is knowledge correct that we can pick from because seeing that test
[00:48.82 - 00:51.30] cases in the past, we can use the template.
[00:51.36 - 00:53.56] We can reuse the template to create new test cases.
[00:53.62 - 00:53.92] Right.
[00:54.70 - 00:58.50] So knowledge can be UI documentation, knowledge can be previous test cases,
[00:58.50 - 00:58.98] for example.
[00:58.98 - 01:01.26] And then I think you also mentioned.
[01:24.34 - 01:29.20] So this page model is, this is UI documentation.
[01:29.26 - 01:29.56] Correct.
[01:29.74 - 01:32.30] Then you are basically creating a JSON out of it.
[01:32.30 - 01:36.58] This is all fine, but not just UI documentation that you can create your
[01:36.58 - 01:38.18] UI documentation into structured data.
[01:38.18 - 01:40.70] You should also use previous test cases.
[01:40.70 - 01:41.68] Few short examples.
[01:42.32 - 01:46.22] So that creating a new one, you will have some reference and things like that.
[01:46.46 - 01:46.68] Okay.
[01:47.50 - 01:47.86] Okay.
[01:47.92 - 01:48.14] Okay.
[01:48.72 - 01:49.04] Yeah.
[01:49.26 - 01:50.00] And, uh,
[01:50.96 - 01:51.50] Kuch rules.
[01:51.58 - 01:51.64] So,
[01:51.64 - 01:52.90] rules,
[01:52.98 - 01:55.28] let's say how to write a test case.
[01:57.55 - 01:57.73] Right.
[01:58.39 - 01:59.25] It can be a rule.
[01:59.41 - 01:59.59] Yeah.
[01:59.73 - 01:59.91] Yeah.
[01:59.91 - 02:00.31] Playbook.
[02:00.37 - 02:00.47] Yeah.
[02:00.47 - 02:01.43] Playbook.
[02:02.43 - 02:02.77] For example,
[02:02.83 - 02:02.97] Ha.
[02:02.97 - 02:03.15] Correct.
[02:03.57 - 02:05.05] Playbook or whatever you want to call it.
[02:05.27 - 02:05.75] Text case.
[02:05.83 - 02:06.19] Playbook.
[02:06.19 - 02:08.71] Okay.
[02:08.71 - 02:09.15] Okay.
[02:09.29 - 02:10.03] So yes,
[02:10.13 - 02:12.05] input will come from zero in zero.
[02:12.11 - 02:13.63] Essentially you will have story.
[02:14.83 - 02:15.31] Uh,
[02:15.83 - 02:17.21] I think a feature and story.
[02:18.93 - 02:20.77] So test case can be for now.
[02:20.85 - 02:22.07] We can say one feature.
[02:22.49 - 02:22.97] What?
[02:24.29 - 02:26.95] We can say test case right now is just totally level.
[02:27.95 - 02:28.61] X story.
[02:28.61 - 02:28.75] Okay.
[02:28.75 - 02:28.89] Okay.
[02:29.89 - 02:31.95] Just ideally test case can be at any level.
[02:31.95 - 02:33.01] It can be a feature level.
[02:33.41 - 02:34.79] It can be a story level.
[02:34.99 - 02:35.97] It can be at,
[02:36.07 - 02:36.37] uh,
[02:36.37 - 02:37.99] increment level both.
[02:38.05 - 02:38.29] They have.
[02:38.29 - 02:40.45] So there are multiple levels in which we can write test case.
[02:40.57 - 02:41.61] For now we will assume key.
[02:42.41 - 02:43.73] Test case is only at story level.
[02:44.01 - 02:44.27] Okay.
[02:44.65 - 02:44.91] Okay.
[02:44.93 - 02:45.73] So a case story,
[02:45.91 - 02:48.41] if I give a story as input for that story,
[02:48.49 - 02:49.33] all the test cases,
[02:49.55 - 02:50.89] applicable should come from output.
[02:50.89 - 02:52.09] But in the story itself,
[02:52.09 - 02:52.59] if you see,
[02:53.25 - 02:56.29] if you see a structure of Jira story,
[02:56.37 - 02:56.53] no,
[02:56.99 - 02:57.41] uh,
[02:57.55 - 03:08.77] so basically like a story will be like this,
[03:08.77 - 03:09.33] uh,
[03:09.33 - 03:12.03] that how we will be operating,
[03:12.03 - 03:12.75] uh,
[03:12.75 - 03:13.67] a certain page.
[03:14.67 - 03:15.01] Right.
[03:15.11 - 03:16.69] Story means user perspective.
[03:16.69 - 03:19.73] It will just tell me I need to build.
[03:19.73 - 03:20.69] I want to use this.
[03:20.69 - 03:21.57] I want to build this.
[03:21.57 - 03:22.07] Okay.
[03:22.07 - 03:22.57] Um,
[03:22.57 - 03:22.99] yeah.
[03:22.99 - 03:23.99] See,
[03:23.99 - 03:27.73] this is a,
[03:27.73 - 03:30.57] this is basically a template template means as a user.
[03:30.99 - 03:31.71] I want to,
[03:31.83 - 03:39.19] I want to have a capability to save my supply protection recommendations so that I can persist.
[03:39.19 - 03:39.79] Basically,
[03:39.79 - 03:40.31] basically,
[03:40.31 - 03:41.57] so I'm saying as a user,
[03:41.57 - 03:43.57] what functionality in a story,
[03:43.57 - 03:45.81] uh,
[03:45.85 - 03:46.75] it's a module.
[03:46.75 - 03:46.99] Okay.
[03:46.99 - 03:50.69] So think at the core technically a module at the end of the day,
[03:51.43 - 03:54.69] developer will take this and convert this into a build module and they'll build it.
[03:55.69 - 03:55.99] Okay.
[03:56.23 - 03:56.65] Okay.
[03:57.05 - 03:57.55] But you,
[03:57.67 - 03:58.45] but for us,
[03:58.51 - 03:59.19] essentially,
[03:59.71 - 04:00.19] uh,
[04:00.31 - 04:01.15] we will have,
[04:02.35 - 04:04.05] as we will not have the technical details.
[04:04.05 - 04:05.19] We will have this just story.
[04:05.57 - 04:05.97] The story,
[04:05.97 - 04:10.41] like if I'm building a save button in supply protection page,
[04:10.79 - 04:11.97] as a user,
[04:12.03 - 04:12.81] I want to basically,
[04:12.81 - 04:13.55] I want to,
[04:13.89 - 04:17.73] I want to save my supply protection plans so that I can base,
[04:17.85 - 04:19.23] I can reuse them for future.
[04:20.01 - 04:20.97] Something like that.
[04:21.53 - 04:24.45] So that means the story talks about supply protection page.
[04:24.57 - 04:25.01] Okay.
[04:25.13 - 04:26.05] And supply protection,
[04:26.15 - 04:27.43] I want to save my plans.
[04:28.01 - 04:30.09] And then there will be some acceptance criteria.
[04:30.09 - 04:31.77] I accept this criteria.
[04:32.19 - 04:33.97] The button should be very visible.
[04:34.45 - 04:34.87] The button,
[04:35.13 - 04:35.53] uh,
[04:35.53 - 04:36.37] button color.
[04:36.49 - 04:36.59] Yeah.
[04:36.59 - 04:38.41] Maybe for example,
[04:38.95 - 04:41.83] or it can be basically certain things like button should be very,
[04:41.83 - 04:43.09] uh,
[04:44.01 - 04:44.33] like,
[04:44.41 - 04:44.75] uh,
[04:45.01 - 04:46.11] button click karne ke baad.
[04:46.15 - 04:47.17] I should be able to,
[04:47.17 - 04:48.47] um,
[04:48.77 - 04:49.43] see the results.
[04:49.55 - 04:50.09] For example,
[04:50.31 - 04:50.45] right.
[04:50.49 - 04:51.21] Save karne ke baad.
[04:51.23 - 04:53.69] I should see the persistent results on the page.
[04:53.69 - 04:54.25] They say,
[04:54.29 - 04:55.31] I can write some five,
[04:55.33 - 04:57.19] six acceptance criteria for,
[04:57.31 - 04:59.61] on what means success for this story.
[04:59.61 - 05:00.79] Ek button build karra ho to,
[05:00.87 - 05:01.39] e button ka,
[05:01.39 - 05:03.63] if this button meets these five,
[05:03.63 - 05:04.25] six criteria,
[05:04.25 - 05:06.71] then the button build is successful.
[05:06.71 - 05:08.51] If these five,
[05:08.51 - 05:09.67] six criteria are not meant,
[05:09.67 - 05:10.93] then the button build is failed.
[05:10.93 - 05:12.43] So that's what we say.
[05:13.01 - 05:13.41] Yeah.
[05:13.59 - 05:15.21] So go through a story structure.
[05:15.63 - 05:16.13] Essentially,
[05:16.13 - 05:17.23] this story will become,
[05:17.33 - 05:17.43] uh,
[05:17.43 - 05:17.89] this thing.
[05:18.05 - 05:19.07] So as I said,
[05:19.13 - 05:19.55] uh,
[05:19.55 - 05:20.49] story,
[05:20.49 - 05:22.41] acceptance criteria,
[05:22.41 - 05:25.35] we take all of this as input.
[05:25.79 - 05:28.57] Okay.
[05:28.63 - 05:29.37] And figma screens,
[05:29.37 - 05:30.15] if figma screens,
[05:30.27 - 05:32.13] it's figma screens can also go as input.
[05:32.71 - 05:33.15] Right.
[05:33.23 - 05:33.91] In some cases,
[05:33.91 - 05:36.13] already figma screens have built.
[05:36.23 - 05:37.99] So you can actually create a test case saying,
[05:38.13 - 05:38.39] uh,
[05:38.39 - 05:39.85] figma screens,
[05:39.93 - 05:40.17] kai around,
[05:40.43 - 05:41.17] match karna hai.
[05:41.17 - 05:41.87] So yes,
[05:41.87 - 05:43.01] screen should look like this.
[05:43.09 - 05:44.09] This screen should look like this.
[05:44.13 - 05:45.91] That can also be a test case that we can generate.
[05:46.55 - 05:46.95] Right.
[05:47.17 - 05:47.61] So,
[05:48.39 - 05:50.07] so these all become input.
[05:50.07 - 05:50.91] Uh,
[05:50.91 - 05:52.41] output is the,
[05:52.41 - 05:53.65] like,
[05:53.85 - 05:56.49] Q-metry is basically a test case management tool,
[05:56.63 - 05:58.51] where we store all the test cases.
[05:58.51 - 06:01.55] So Q-metry ga input template ke masat match karna hai.
[06:01.61 - 06:03.25] This is the input template for Q-metry.
[06:03.79 - 06:05.79] So each test case will have steps.
[06:06.25 - 06:08.49] Each test case will have some release cycle mapping.
[06:08.59 - 06:09.89] We don't need to care about all of this.
[06:10.41 - 06:10.87] At least,
[06:11.37 - 06:11.57] um,
[06:11.93 - 06:12.87] a test case name,
[06:13.23 - 06:14.03] test case description,
[06:14.31 - 06:15.23] what is the priority?
[06:15.83 - 06:16.61] And then steps.
[06:18.19 - 06:19.19] If we can come up with,
[06:19.19 - 06:19.41] uh,
[06:19.41 - 06:23.85] we will get from Zira only,
[06:24.11 - 06:24.63] more or less.
[06:25.11 - 06:25.31] So,
[06:25.87 - 06:26.49] um,
[06:27.07 - 06:28.35] if we create this template,
[06:28.81 - 06:30.07] if we create this first,
[06:30.27 - 06:31.67] then we can basically discuss.
[06:33.25 - 06:33.53] Hmm.
[06:34.79 - 06:35.09] Hmm.
[06:36.15 - 06:36.67] Okay.
[06:36.75 - 06:36.97] So,
[06:37.03 - 06:37.27] uh,
[06:37.27 - 06:37.51] like,
[06:37.59 - 06:37.83] uh,
[06:37.83 - 06:39.21] it will be creating,
[06:39.21 - 06:39.77] uh,
[06:39.77 - 06:43.17] the output in such a way that it will be exportable in,
[06:43.17 - 06:43.41] uh,
[06:43.41 - 06:43.59] G,
[06:43.71 - 06:44.19] uh,
[06:44.19 - 06:45.23] this Q-metry.
[06:46.81 - 06:48.13] So this thing also,
[06:48.13 - 06:51.69] Harsha,
[06:54.70 - 06:55.16] am I audible?
[06:59.69 - 06:59.95] Hello?
[07:01.05 - 07:01.27] Uh,
[07:01.27 - 07:01.55] yes,
[07:01.59 - 07:01.85] Harsha.
[07:02.41 - 07:02.59] Uh,
[07:02.59 - 07:02.79] so,
[07:02.89 - 07:03.15] uh,
[07:03.15 - 07:03.81] the output,
[07:03.81 - 07:04.23] uh,
[07:04.23 - 07:07.43] should be in such a way that it should be exportable to,
[07:07.43 - 07:07.99] uh,
[07:07.99 - 07:08.57] uh,
[07:08.57 - 07:09.05] Q-metry.
[07:11.55 - 07:11.81] Correct.
[07:11.97 - 07:13.31] Output should be exportable to Q-metry.
[07:13.33 - 07:13.93] Ideally,
[07:13.93 - 07:14.47] yes,
[07:14.47 - 07:16.45] integration player build karengi.
[07:16.51 - 07:18.33] So that it can be pushed directly to Q-metry.
[07:19.27 - 07:19.43] Uh,
[07:19.55 - 07:26.17] so ideally we should build a UI where what I can say is UI may
[07:26.17 - 07:26.89] honna chahiye ki,
[07:26.89 - 07:28.83] I will input a Jira test case.
[07:28.95 - 07:30.55] Ki a test case chahiye mujay bulge.
[07:30.87 - 07:31.35] Sorry,
[07:31.45 - 07:31.97] Jira story.
[07:32.31 - 07:33.33] This is a user story.
[07:33.51 - 07:34.19] This is the project.
[07:34.27 - 07:35.79] I will give some inputs in Jira.
[07:36.45 - 07:36.97] Hmm.
[07:37.19 - 07:37.47] Okay.
[07:37.95 - 07:39.61] And then I will say generate test cases.
[07:39.93 - 07:41.69] So it will generate some test cases.
[07:41.69 - 07:43.27] If I'm okay with the test case,
[07:43.27 - 07:44.55] I should say push to Q-metry.
[07:44.55 - 07:45.89] It will get pushed to Q-metry.
[07:45.99 - 07:46.51] That is the flow.
[07:47.77 - 07:47.93] Hmm.
[07:47.93 - 07:48.19] Hmm.
[07:49.53 - 07:49.83] Okay.
[07:49.99 - 07:51.29] So it's simple application.
[07:51.51 - 07:51.93] Jaha pe,
[07:52.47 - 07:56.57] you can connect to Jira and then fetch all the user stories.
[07:56.79 - 07:59.01] And for whichever user stories you want,
[07:59.25 - 08:01.05] the application should create the test cases.
[08:01.05 - 08:02.37] And then what test cases,
[08:02.43 - 08:03.87] I'm not going to push.
[08:03.87 - 08:04.05] Okay.
[08:06.05 - 08:06.33] Hmm.
[08:06.87 - 08:09.43] And also the story story from the Jira.
[08:09.57 - 08:09.79] Okay.
[08:11.87 - 08:12.75] Correct story from the Jira.
[08:13.21 - 08:16.33] And then we can basically measure some coverage.
[08:16.95 - 08:18.61] You already have a way of,
[08:18.87 - 08:23.43] we don't have a specific way of covering the measuring the coverage,
[08:23.85 - 08:24.53] but essentially,
[08:24.53 - 08:25.93] we have a type of test cases.
[08:25.93 - 08:29.17] So we are saying everything can be a part.
[08:30.05 - 08:32.29] You have these 12 types of test cases.
[08:32.29 - 08:32.53] No.
[08:32.75 - 08:32.95] Here.
[08:35.53 - 08:36.01] Security.
[08:36.01 - 08:36.97] But at least.
[08:37.19 - 08:37.63] Right.
[08:39.89 - 08:41.33] Or maybe you keep security for now.
[08:41.43 - 08:41.57] This.
[08:41.95 - 08:42.21] Whatever.
[08:42.45 - 08:42.87] This is one,
[08:42.91 - 08:43.01] two,
[08:43.07 - 08:43.23] three,
[08:43.33 - 08:43.55] four,
[08:43.55 - 08:43.87] five,
[08:43.87 - 08:44.07] six,
[08:44.11 - 08:44.29] seven,
[08:44.39 - 08:44.53] eight,
[08:44.53 - 08:44.73] nine,
[08:44.79 - 08:44.93] 10,
[08:44.93 - 08:45.11] 10,
[08:45.21 - 08:45.27] 10.
[08:45.27 - 08:46.69] Let the agent choose.
[08:47.03 - 08:47.97] Let the agent choose.
[08:47.97 - 08:48.83] Let the agent choose.
[08:48.83 - 08:49.53] Whatever you want.
[08:49.53 - 08:51.03] But I'm just saying ultimately,
[08:51.13 - 08:53.85] we have to measure that we have to measure that we have to measure that.
[08:53.85 - 08:55.65] That we have to measure that across.
[08:56.23 - 08:58.19] If something is applicable,
[08:58.31 - 08:58.85] it should be there.
[08:58.95 - 08:59.51] For example,
[09:00.39 - 09:01.83] if my test case,
[09:02.03 - 09:04.21] if my user story has nothing to do with security,
[09:04.35 - 09:04.89] for example,
[09:05.53 - 09:06.95] if that test case has skipped,
[09:07.13 - 09:07.69] then it is fine.
[09:08.35 - 09:09.09] But let's say,
[09:09.23 - 09:11.01] if my user story has a login involved,
[09:11.29 - 09:12.95] and I'm not testing for security,
[09:12.95 - 09:14.25] maybe you should flag it.
[09:14.71 - 09:15.37] That it doesn't have coverage.
[09:15.85 - 09:18.37] It doesn't have coverage in the test case suite.
[09:18.37 - 09:19.93] Or let's say,
[09:20.45 - 09:22.09] boundary test cases.
[09:22.29 - 09:23.79] Like if I'm inputting some value,
[09:24.33 - 09:24.91] for example,
[09:25.05 - 09:25.35] generally,
[09:25.47 - 09:28.03] I have to take only values from zero to 10.
[09:28.57 - 09:28.95] Let's say,
[09:29.01 - 09:30.09] I have to input 18,
[09:30.29 - 09:31.03] and then I have to see,
[09:31.11 - 09:33.87] it should reject 18 as an input.
[09:34.81 - 09:35.03] Right?
[09:35.45 - 09:36.15] Like a field.
[09:36.39 - 09:37.65] So now you can say that,
[09:37.75 - 09:37.89] hey,
[09:37.95 - 09:38.13] like,
[09:38.35 - 09:39.15] if I'm doing 18 input,
[09:39.55 - 09:39.93] then it's wrong.
[09:40.59 - 09:41.65] If I'm doing 18 output,
[09:41.91 - 09:42.31] then it's wrong.
[09:42.55 - 09:42.95] Ideally,
[09:43.89 - 09:45.19] if the test case is not done,
[09:45.25 - 09:45.95] then you should flag it.
[09:45.95 - 09:47.71] That it doesn't have boundary value test case.
[09:47.71 - 09:50.89] So that is second step.
[09:51.11 - 09:51.89] So it's reflection.
[09:52.11 - 09:55.85] Basically agent will kind of reflect on its output.
[09:56.33 - 09:57.53] So that it can review it.
[09:57.81 - 09:58.13] Basically,
[09:58.23 - 09:58.75] a core agent.
[09:58.87 - 10:02.13] Like it will do a LLM.
[10:15] okay fine so like
[10:21] abhi to phase zero me Claude Code se karna hai (right now, Phase 0 is to be done with Claude Code)
[10:24] or we are getting nothing from Jira right now
[10:28] to abhi jo context hai humare paas (so the context we have right now -)
[10:31] Jira ka data you generate synthetically from Claude Code
[10:39] uska na QMetry ka - nahi, Jira ka (not QMetry's - Jira's)
[10:43] the input is - Jira bhi JSON hi dega na, wo JSON data (Jira will also give JSON)
[10:45] you can generate as synthetic data for Aurora [name unclear]
[10:51] so some 5-6 user stories for Aurora on which you can test
[10:57] okay / okay / yeah / alright
[11:02] Yeah. All right. OK. OK. All right.
[11:08] Thank you. Thanks. Bye.

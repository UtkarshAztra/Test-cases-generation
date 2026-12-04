# Meeting 3 - Transcript

- Recording: 2026-12-01, 19:23 IST, about 38 min
- Engine: local Whisper `turbo` (faster-whisper, CPU int8, VAD on). No speaker diarization.
- Names are replaced with roles: [Lead], [Developer], [RAG Engineer], [Teammate] (organisation policy: no PII).
- Common mis-hearings: "Q metric"/"Qumetri"/"cumulative" = QMetry; "zero" (in context) = Jira; "rag"/"rap"/"red" = RAG; "face" = FAISS; "QD rent" = Qdrant; "onology" = ontology.
- Some lines repeat (Whisper repetition), for example "let's say we have these four as our knowledge base".

---

[00:01] Because just on the AI part and the backend part properly and the integration part, more
[00:09] or less will be done.
[00:10] So front end, I will not, I don't think we'll take a lot of time.
[00:14] And this guy's timeline you saw now, this guy was saying by the end of this month, only
[00:18] we need to start rolling out this, that and all.
[00:21] So my guess, I'm guessing at least that let's say if we target because, so because there
[00:30] are like two things, one is essentially we also have dependency on their infrastructure.
[00:34] Correct.
[00:35] We need to get accesses.
[00:37] We need to be able to get accesses both to core infra.
[00:41] We all like cloud infra.
[00:43] We also need to get access to that.
[00:46] So that if that dependency is resolved in the next one week, no, at least then maybe we
[00:53] can target end of December is what I was thinking.
[00:56] Otherwise I think, otherwise we don't know.
[00:59] Like, I don't know when we can deploy this and all, but that part is fine.
[01:03] But at least from our end, no, let's say in our local, in our infra, we should be able
[01:09] to, we should be able to kind of build this agent out.
[01:13] Um, in from like, we can be local, right?
[01:16] We can build it locally.
[01:18] We have LLM access and all of that.
[01:20] So we can just build it locally in our, uh, laptops.
[01:24] So, or less, or if needed, we can deploy it on AWS also, because we have access to it.
[01:30] We have some AWS credit, so we can deploy in AWS and test.
[01:33] So at least we can kind of remove the dependency on their infrastructure and, uh, we can deploy
[01:40] it in within our, within our infrastructure.
[01:42] And then we can do some testing.
[01:44] Um, so that once we get access to the infrastructure, at least we can just move.
[01:48] So we can remove the dependence in that way.
[01:52] Right.
[01:53] So, um, that is what my thought is.
[01:57] So first is test case generation.
[01:59] Second is UI testing automation.
[02:01] UI testing automation.
[02:02] I think I have to share something.
[02:04] No, I'm forgetting.
[02:05] I'll, I'll push it today.
[02:06] I'll definitely push the harness part today.
[02:08] The harness you told us.
[02:10] Hmm.
[02:11] I'll push it today for sure.
[02:13] But that is, um, but that I think you can, uh, but that is not really like, uh, what I
[02:20] will push is a little bit more like very rudimentary.
[02:23] Okay.
[02:23] So that I used for testing a couple of things.
[02:26] So we need to build on that, but that is secondary.
[02:30] So we can do that next.
[02:32] We don't need to do that right away.
[02:34] First.
[02:34] I think the, uh, Q metric to zero zero to Q metric is important.
[02:39] No, that, but let's kind of finish it off.
[02:42] Okay.
[02:42] Yes.
[02:44] So, uh, yeah.
[02:49] So, uh, I want to ask about like, is there any rap thing you want to integrate in the
[02:55] agent?
[02:55] Yeah.
[02:56] That's what I was telling us.
[02:57] He's like, uh, you, did you guys talk?
[03:00] Did he just connect?
[03:01] Yeah.
[03:02] He told me, he told me, he gave me like, uh, first he told me about the rag, uh, thing
[03:07] integration.
[03:08] And, but I don't know the whole context right now.
[03:11] And, uh, the, another, like he gave me the GitHub, uh, to convert the Figma designs into,
[03:17] uh, like, uh, in, in, in our way.
[03:21] Yeah.
[03:22] So that's.
[03:24] Figma design into layout.
[03:26] Yeah.
[03:27] Yeah.
[03:27] Layout.
[03:27] Yeah.
[03:27] So, you know, very next thing I am planning to, you know, we are planning to do is, you
[03:35] know, what I said, like we need, uh, for, um, you know, the sector to get the context from
[03:43] different sources.
[03:43] Right.
[03:44] Like there will be PDF or like, you know, there will be PDF, that kind of documents.
[03:51] Right.
[03:53] Hmm.
[03:54] So we need something, uh, no, uh, thing in my top of my head is like we should need, uh,
[04:04] you know, the user will update, upload the PDF.
[04:07] We need, uh, some way to convert the PDF to markdown.
[04:11] Then, you know, use it in the right.
[04:14] Right.
[04:15] Correct.
[04:17] Yeah.
[04:17] So what I think is first to build is that kind of system, like, you know, first, uh,
[04:22] big, that kind of features, like, you know, uh, for PDF for Figma, uh, and, uh, yeah.
[04:33] Yeah.
[04:33] Yeah.
[04:34] True.
[04:34] True.
[04:34] Correct.
[04:35] I agree.
[04:36] So, so, but I will tell you not just markdown conversion.
[04:39] What I will tell is essentially, see, there are now assume, let's say, forget the user
[04:44] part.
[04:44] Okay.
[04:44] So user is uploading that is second.
[04:46] Now let's say you already have documents in a object store.
[04:50] Okay.
[04:50] For now, assume that the object stories, we can assume that our object stories, some local
[04:56] windows files or whatever we have.
[04:58] So let's say local windows, you have all these files.
[05:00] Okay.
[05:00] First solve.
[05:01] First, let's kind of solve step by step.
[05:04] So let's say we have, uh, maybe some PDFs, like you said, then you have some Figma files.
[05:14] So yeah, then you have, these can be, I'll call this requirement PDFs.
[05:23] Okay.
[05:23] So the functional requirement PDFs, requirement documents and all of those things.
[05:27] Okay.
[05:28] Yeah.
[05:28] Okay.
[05:29] Uh, functional requirement documents.
[05:31] So let's say we have these four as our knowledge base.
[05:34] Okay.
[05:34] Now each of these needs to convert.
[05:35] Okay.
[05:36] So let's say we have these four.
[05:37] Okay.
[05:38] So let's say we have these four as our knowledge base.
[05:39] Okay.
[05:40] Now, each of these needs to convert.
[05:41] Okay.
[05:42] So let's say we have these four as our knowledge base.
[05:43] Okay.
[05:44] And then maybe certain things around, like past test cases.
[05:45] Okay.
[05:46] So let's say we have these four as our knowledge base.
[05:47] Okay.
[05:48] Now each of these needs to convert, not just into a mark down.
[05:51] First, we need to extract metadata.
[05:52] like past test cases.
[05:56] Okay.
[05:57] So let's say we have these four as our knowledge base.
[06:00] Okay.
[06:01] Now each of this needs to convert not just into a markdown.
[06:06] First, we need to extract metadata.
[06:08] So this metadata standard is what we need to set.
[06:11] Metadata means which product this belongs to.
[06:14] Right.
[06:15] So let's say because there are multiple products that we are managing,
[06:18] which products this belongs to is one way of tagging metadata.
[06:22] Second thing is what screens this product will kind of touch or what
[06:26] functionalities screens or functionalities or whatever we want to call it as,
[06:31] that this product, this document will kind of cut across is something we need to tag.
[06:34] Right.
[06:35] Then we need to basically tag some things like screens or functionalities, tags,
[06:41] what kind of components, what all components does this product talk,
[06:48] does this requirement talk about, right?
[06:50] It can be components, it could be functionality screens, whatever.
[06:53] So let's say basically we extract this metadata.
[06:57] Okay.
[06:57] For everything, not just for, or I'll just say.
[07:02] For every source, we need to consistently be able to extract metadata.
[07:07] Because our search becomes easier.
[07:10] If we have the right metadata, if our search is always semantic, no, it will not work.
[07:16] So we need to basically have this metadata.
[07:19] We can have different types of metadata.
[07:20] We can define that, but first let's assume this way.
[07:24] Then essentially you convert this metadata.
[07:26] Then you convert this into, then next step is markdown.
[07:30] So this is a markdown.
[07:31] Like you said, this converting this into some, I'll call this summarized markdown.
[07:36] Okay.
[07:37] So this markdown means essentially requirement docs will have its own way of summarization.
[07:42] Figma files will have layout.
[07:44] Okay.
[07:45] So for me layout is essentially, it should have some fixed format, a simple, it can be
[07:52] a simple descriptive format or some YAML format or some JSON format, whatever it is, but it
[07:59] should just have, it should basically list down what all components are there in the screen.
[08:03] Each component, what it does, where is the component component is in the left pane, top pane,
[08:08] bottom pane, something like that.
[08:10] Okay.
[08:11] And then in this metadata, we should have also, we should also track whether it is active or
[08:17] past, right?
[08:19] So active means essentially something that I'm using today.
[08:22] So let's say this Figma file is the latest Figma file.
[08:25] So I'm tagging to that, but let's say this is a past one.
[08:30] We should kind of not use it, right?
[08:31] So we should keep tagging.
[08:33] We should keep, we should be able to track, which is the latest, which is the old one and
[08:37] things like that.
[08:38] And then create this summarized markdown from, and then basically create a summarized markdown,
[08:43] which, which comes first, which comes second is like, fine.
[08:47] Like I can maybe first the markdown will come, then the metadata will come.
[08:51] But this part, if we are able to create now this, from this, we can be, from this, we can kind
[08:57] of embed these files.
[09:01] So there will be two types of embeddings.
[09:04] One is semantic embeddings.
[09:10] So we can, if the documents are long, then we might need to do chunking and all of that.
[09:15] But let's say, for example, I'll keep the full pipeline for now.
[09:19] Chunking embedding.
[09:20] Right?
[09:21] Chunking and embedding.
[09:24] That could be one flow.
[09:26] But other thing is just keywords.
[09:28] Okay.
[09:29] So we will build like a, yeah, from here, we basically build like a hybrid vector search
[09:42] engine.
[09:43] Okay.
[09:44] So hybrid vector search means keywords, keywords are nothing but metadata.
[09:49] So you can search by metadata or you can basically search by embeddings and you can find the relevant
[09:56] documents from this source and then you can use it for your, like you can basically use it for your lookup and all of that.
[10:06] That is one, that is one thing.
[10:10] Right?
[10:10] So yeah.
[10:15] So essentially this is one, this is one part of the flow once again.
[10:29] So this is one part of the flow that we can kind of look at.
[10:32] I would say this one person can work on this.
[10:35] Correct.
[10:37] Uh, getting the documents, interesting, the documents, creating this layer ontology.
[10:41] There are other things that we have to work on because keep, see for now I'm just calling it keywords.
[10:45] Ideally I should call this ontology.
[10:46] I should create an ontology of.
[10:49] Um,
[10:50] like what I mean by ontology, think of it like a structure structure means essentially you will have products.
[10:56] Within products, you will have screens within screens.
[10:58] You will have that.
[11:00] You will have a hierarchy of search.
[11:02] You will not search just based on some random keyword, but you will search through a hierarchy.
[11:06] First, you will try to find the product.
[11:08] This is this test case is referring to.
[11:10] Then within the product, which screens, is it kind of talking about?
[11:13] Talking about which or which screens is, um, user story will kind of impact within the screens.
[11:19] So essentially a hierarchy of, a hierarchy of, um, I'll call it hierarchical ontology, but yeah, a hierarchy of search that we need to create.
[11:32] Like how you, when you store it in a folder, and you store something in a, a store a file in a folder, you will have a hierarchy of search.
[11:39] No, so basically all your projects first top level folder will be a project next level.
[11:45] Maybe we'll be like some screens within the project or some, uh, modules within the project.
[11:50] Then next level within the module, you might have certain, uh, functionalities within functionalities.
[11:55] You might have certain, um, maybe certain, like certain things.
[11:59] So you will create some higher ontology and you will store the technology.
[12:03] So that search becomes easier.
[12:05] So when we search also, we will do hierarchical search.
[12:11] Okay.
[12:12] So we call it this hierarchical search.
[12:14] When I say hierarchical search, it's actually, it means that you're searching through top down hierarchy.
[12:19] You are going from a product to, um, to the specific requirement to find which document is relevant in this list.
[12:28] Right?
[12:28] So this is something that we need to do.
[12:31] This is entirely for me.
[12:32] This is one part.
[12:32] Why we are doing this is essentially, uh, because you need context, right?
[12:38] So if you're writing a test case for me, when I'm writing a test case, the test case has something called steps.
[12:47] Correct.
[12:48] Um, so this basically the steps should be as detailed as possible so that anyone like, I don't know anything about the application.
[12:59] Right.
[13:00] I should be able to log in and I should be able to process these steps.
[13:05] Right.
[13:05] So, so if that is, if that is the requirement, no?
[13:11] Yeah.
[13:13] Yes.
[13:16] Test cases means previous test cases, right?
[13:25] Which test case is here?
[13:28] Yes.
[13:28] Yes.
[13:28] This is also not needed.
[13:37] This is mostly for few short examples and things like that, because you need LLM to have some context, right?
[13:44] Few past similar module.
[13:46] I wrote this test case, so it can become a reference for it.
[13:49] So this is one engine that we have to build a knowledge engine.
[13:53] Think of it like a knowledge engine that will, that will store and manage documents.
[13:57] Okay.
[13:58] That is one.
[13:59] And then essentially what we have to output is basically test case.
[14:03] So the core is still an agent, right?
[14:05] This agent, like what you have would curse, right?
[14:09] This agent should be able to take in, uh, like what you have yesterday.
[14:15] This agent should be able to take in some context.
[14:17] Okay.
[14:18] This context can be some document.
[14:22] This context can be from file, Figma file, whatever.
[14:25] So any, this context is essential.
[14:27] Think of like, this is a set of markdown documents.
[14:31] Okay.
[14:33] So you forget where this markdown document is coming from.
[14:36] Ideally, the search should give the document.
[14:39] Correct?
[14:41] Yes.
[14:41] This is how we link.
[14:42] Correct?
[14:43] So then you have a book.
[14:45] Ownedology, right?
[14:46] Keywords.
[14:48] Which one?
[14:49] Like, um, what will be the, uh, you know, that hierarchical onology will be using, uh, in
[14:56] our pipeline?
[14:57] Like, is it a tool or something to search?
[15:03] Yeah.
[15:03] I'll explain once.
[15:04] Okay.
[15:05] I'll explain the ontology part again.
[15:06] So I'll tell you what ontology means and I'll explain it.
[15:10] But so it should take context.
[15:12] It should take our playbook.
[15:13] Correct.
[15:14] And it should basically take a user story and it should output test case.
[15:22] Yeah.
[15:23] So now this forms our pipeline.
[15:28] Okay.
[15:29] So this pipeline has two parts.
[15:30] One is essentially this knowledge management part.
[15:33] Second is the core agent agent, which takes context playbook and then basically drafts a test case.
[15:41] Okay.
[15:41] So this is how we split the effort.
[15:42] One person will work on the pipeline.
[15:45] The rag part.
[15:46] One person will basically just work on the core agent.
[15:49] And I think since you're already working on core agent, maybe you can take a brag or I don't know how you guys are splitting, but you can do it this way.
[15:57] Okay.
[15:58] Okay.
[15:58] Okay.
[15:58] And because this is simpler, no?
[16:00] This part is simpler.
[16:01] Okay.
[16:01] Once this is done, ISCO, I need integration.
[16:05] Basically, this test case should integrate with Qumetri.
[16:08] Okay.
[16:08] And I think [Teammate] has some Qumetri account.
[16:12] You can check once with [Teammate] on, maybe we can check once on Thursday when he, when we are in Thursday, we discuss when we are there in person.
[16:22] And as we can discuss and you can update, but I'm just saying instead of waiting for their accesses and all, we can basically test with our Jira account and we can, we can basically build integration with our Jira account.
[16:35] No.
[16:36] So this part.
[16:37] I tried it once.
[16:39] There is a free trial or something.
[16:40] I think 14 days.
[16:41] Hi.
[16:43] Hello.
[16:50] Hello.
[16:51] Yeah.
[16:51] There is 14 day free trial or something.
[16:55] Yeah.
[16:55] And I think [Teammate] has some account.
[16:58] Okay.
[16:58] He took some account for some POC or something.
[17:01] You can check with.
[17:02] Yeah.
[17:02] Free trial for Qumetri, you mean?
[17:04] Qumetri also?
[17:06] Yeah.
[17:06] Qumetri.
[17:07] Absolutely.
[17:08] I didn't know that Qumetri is also inside Jira.
[17:12] That QTM 4J.
[17:13] So I created an account in Qumetri and also in Jira.
[17:18] Then I found out Qumetri can be inserted as an app inside the Jira.
[17:25] So I tried to connect the Jira to, you know, the standalone app, the original Qumetri, but
[17:31] I couldn't.
[17:32] I don't know.
[17:33] So this part, I think, if you are working already on this agent, no, this part, the main agent, you can also work on the, you can also look at Qumetri Jira integration.
[17:49] Okay.
[17:50] Yes.
[17:50] Yes.
[17:50] Yes.
[17:50] No problem.
[17:51] I'll see that actually it was my plan.
[17:54] Yes.
[17:55] So you, so you work on this entire, this pink part.
[17:59] I'll share this.
[18:00] So this entire pink part that is there, of course you can look at this part.
[18:05] I think because anyways, more or less you designed this.
[18:08] So I think more or less you can kind of just build it out.
[18:12] Right.
[18:12] Take some, um, there is already this Jira account.
[18:17] We have no, uh, we already have Jira account.
[18:22] Correct.
[18:22] Uh, that's the.
[18:25] No.
[18:26] CCA.
[18:27] CCA.
[18:27] Okay.
[18:27] Okay.
[18:28] Okay.
[18:30] Okay.
[18:32] Did you log into your CCA credentials?
[18:36] Yes.
[18:36] Yes.
[18:37] Uh, us may Jira account.
[18:39] You should have received a Jira invite also.
[18:41] Okay.
[18:42] Okay.
[18:42] I'll see that.
[18:51] So, yeah.
[18:53] Yeah.
[18:53] So here itself, see if you can create, because here, I don't know.
[18:57] I couldn't find an access for eight days and all of that, because I think because we
[19:01] are not, uh, because this is an org account now.
[19:05] So I couldn't find a way of creating API keys and all of that here.
[19:10] Where did you find cumulative here?
[19:12] Actually, actually I have a little bit of idea in this.
[19:15] I didn't plan.
[19:17] Their account.
[19:19] I was a little afraid because it's clients.
[19:21] Right.
[19:21] So I created my, from my personal.
[19:24] Gmail.
[19:25] Actually we can, we can export data from here.
[19:29] We can export data from here.
[19:31] Uh, like in a Jason format.
[19:33] Uh, I'll, uh, like, uh, I have done a little bit of research, uh, but, uh, uh, I don't
[19:38] know how to do it practically, but yeah, I'll, I'll, uh, do the research on it.
[19:42] No, but see, we don't need to export data.
[19:46] But love historical test cases.
[19:48] We can export.
[19:48] Okay.
[19:49] That is fine.
[19:50] Uh, but, but the one time knowledge base create, we can export and create it.
[19:55] That's okay.
[19:56] But I realize real time.
[19:58] That means the user will say, I need this.
[20:01] I need a test case for this user story or whatever it is.
[20:04] Or let's say I can say that like all the user stories under this feature needs to have a
[20:09] test case or things like that.
[20:11] It needs to crawl the zero real time and it needs to get it.
[20:14] So it's Kelly.
[20:16] Yeah.
[20:16] There is already, uh, APIs, but the thing is our, uh, CCI account, no, our client account,
[20:23] it, uh, it doesn't give us access to create.
[20:26] I don't think it will give us.
[20:28] Yeah.
[20:29] Obviously it will not give us access to create the APIs and all of that.
[20:33] Okay.
[20:34] So that is the problem.
[20:36] So what you can do is you can do it with some personal account, or I think for Sprint
[20:41] or you're saying, if you're using Jira, see, get some Astro, Astro account as far as I know.
[20:47] So we can use that to kind of, uh, you get, we can use that to create, we can use that
[20:53] to test this.
[20:54] Right.
[20:55] Okay.
[20:56] Yes.
[20:57] Yes.
[20:58] Actually, I think this, this will be the [RAG Engineer] part because he is getting all the, uh,
[21:03] organized for input.
[21:04] So like I'll be with the, uh, this thing, uh, the Q metric part and he, uh, he'll do the,
[21:13] uh, uh, this is Jira part.
[21:16] Integration.
[21:17] I understand.
[21:20] Uh, G from Jira, we will get the input and, uh, [RAG Engineer] is basically working on the input.
[21:27] He's creating rag and all, uh, for the agent.
[21:29] Yeah, but no, no.
[21:30] So there are two integrations.
[21:31] No, one is one time integration.
[21:32] See, for [RAG Engineer], no, he doesn't need to connect to Jira.
[21:37] Like you said, he can go to Jira, download all the historical test cases and save it.
[21:43] That's all.
[21:44] Okay.
[21:45] Okay.
[21:46] Okay.
[21:47] He doesn't need to actually do any integration.
[21:48] That's what I'm trying to say.
[21:50] You need to do integration because yours is a real time use case.
[21:54] Correct.
[21:55] You user will say, yes, yes.
[21:57] Then you're asking for [RAG Engineer].
[21:58] No, he will only basically.
[22:00] [RAG Engineer], whatever you have done, you can share, uh, whatever you have tried, you can share
[22:05] with the, but I'm just saying, as this doesn't, if this is building the rack pipeline, he doesn't
[22:10] need that pipeline.
[22:11] So I will not do real time thinking.
[22:13] No, I can basically, uh, I can do once in a month refresh later on for basically first
[22:22] X static pipeline B.
[22:23] If it's created, that is more than enough.
[22:25] Okay.
[22:26] And then later you can keep having incremental part to the pipeline.
[22:31] So because this pipeline is, this pipeline has one time setup right now.
[22:35] I'm only talking about one time setup, but there is also incrementality.
[22:38] Incrementality means the functional requirement is getting updated.
[22:41] So the document will get updated.
[22:43] Figma will get updated.
[22:44] Uh, training materials can get updated.
[22:47] Maybe the past test case is not very big problem, but at least these three are there.
[22:52] No, these three can keep getting updated from time to time.
[22:55] Right.
[22:56] And as they keep getting updated, you have to keep refreshing.
[22:59] You have to keep tracking it.
[23:01] Embeddings update.
[23:02] Keywords update.
[23:03] And all of that you have to do.
[23:05] So, uh, that is an incrementality part.
[23:08] So, but still I'm saying that also doesn't need any.
[23:10] That also doesn't need any integration.
[23:11] He just needs to, uh, tag a new version and then he needs to work out of it.
[23:16] So that part I will not, uh, that's why I'm saying integration.
[23:21] You figure out what let him focus a little bit on the pipeline because pipeline is also
[23:25] complex.
[23:26] It's not so simple.
[23:28] So, okay.
[23:29] And you will also, once you're done with this, you should also work on the pipeline with him.
[23:33] But yeah.
[23:34] So, so you build this part with [Teammate] and this car also set up like an evaluation.
[23:42] LLM as a judge, some deeper framework.
[23:45] No.
[23:46] Okay.
[23:47] So just set up an evaluation framework for evaluating the outputs.
[23:51] Say you have some tests, you have some criteria.
[23:55] It has case should be dismissed.
[23:57] Deep test case should be basically this much.
[23:59] Test case should have test steps that are very clear.
[24:03] So you might have some criteria or criteria established for us to be able to test the test
[24:09] case outputs and all of that.
[24:10] You have to set up an evaluation layer.
[24:13] No.
[24:14] Okay.
[24:15] Okay.
[24:16] And I was saying yesterday, no, is agent.
[24:19] He break it into two parts.
[24:21] One agent should be a reflection agent that we look at some rules and tell that whether
[24:27] the agent, whether the output is following some rules or not.
[24:30] And then you have some, when then, when you have like a normal generation agent, generation
[24:34] means this agent will actually create the test case.
[24:37] Reflection agent will review the test case.
[24:39] Think of it like that.
[24:40] So that, um, so that if this agent is hallucinating or if it is not giving some details, this agent
[24:48] can point out that you don't give details and this can go back to this agent to improve.
[24:53] Okay.
[24:54] Okay.
[24:55] So build something like this.
[24:57] You already started.
[24:58] Yes.
[24:59] Yes.
[25:00] I already started.
[25:01] Actually I'm on the cloud code part.
[25:03] I'm working on the, uh, uh, input part only because, uh, like there are few things I
[25:09] need to, uh, confirm from the team, uh, for, for, uh, like previous test cases and all.
[25:15] Yeah.
[25:18] Previous test cases.
[25:19] What do you want?
[25:20] No, not previous test cases.
[25:22] It is, uh, regarding the, uh, this, uh, login page and, uh, support, uh, uh, supply, uh,
[25:27] supply protection page only.
[25:28] So there are a few, uh, doubts.
[25:29] Yeah.
[25:30] There were a few doubts.
[25:31] So, uh, there were 11 questions.
[25:32] So almost like, uh, three of them are left.
[25:33] So, uh, maybe like, uh, I need to connect with, uh, [Teammate] for this.
[25:35] Yeah.
[25:36] Okay.
[25:37] So, okay.
[25:38] So, okay.
[25:39] So, okay.
[25:40] So, um, yeah.
[25:41] Uh, for the red part, do you have any, you know, I can mind, like we can, I have implemented
[25:42] red before using QD rent.
[25:43] Uh, yeah.
[25:44] Uh, yeah.
[25:45] Uh, yeah.
[25:46] Uh, for the red part, do you have any, you know, I can mind, like we can, I have implemented
[25:57] red before using QD rent.
[25:59] And, uh, there are other things like chroma, et cetera.
[26:03] Do you have anything in mind that I should use specifically?
[26:06] Oh, I should research unit and just the best.
[26:09] Yeah.
[26:10] Yeah.
[26:11] Yeah.
[26:12] I'm just showing something.
[26:13] Okay.
[26:14] There is something called auto ontology.
[26:19] Okay.
[26:20] Okay.
[26:21] Okay.
[26:22] Okay.
[26:23] Okay.
[26:24] Okay.
[26:25] Hmm.
[26:26] So you can use something like this, but this is a little complex.
[26:35] First, you need to understand what is an ontology.
[26:37] Okay.
[26:38] Uh, I would say, so first I think what you can do, uh, forget this part.
[26:41] Okay.
[26:42] Uh, I would say, so first I think what you can do, uh, forget this part.
[26:48] Okay.
[26:49] Uh, I would say, okay.
[26:50] Okay.
[26:51] Uh, forget the ontology part, implement a simple hybrid search.
[26:55] Okay.
[26:56] And then, um, for vector database, you can use, we don't know what is their stack.
[27:02] So for vector database, just use face.
[27:04] Okay.
[27:05] Facebook.
[27:06] This is a in-memory vector database.
[27:08] So this, I think you can use it.
[27:10] So use face or PG vector is there.
[27:12] No, you could actually use PG vector post this database.
[27:15] Okay.
[27:16] Um, so you can spin up postgres locally and use it.
[27:19] No.
[27:20] So what you do is focus on the extraction.
[27:23] Like you said, focus on the extraction part, creating this markdown and then creating some
[27:28] metadata in metadata.
[27:29] When you're creating fix the metadata that you want.
[27:33] So like I said, let's create some higher, like think of see ontology is nothing but a hierarchy.
[27:39] Okay.
[27:40] So essentially, um, you have, so let's say, okay.
[27:50] Okay.
[27:53] Actually I'll create here only so that it's tracked in a single place.
[27:57] So let's say you have like a hierarchy of things.
[28:00] Okay.
[28:01] So product within product, you will have product means project or whatever within product, you
[28:07] will have maybe some, something called as apps.
[28:10] Apps means each app is a microservice.
[28:12] You can think of, right.
[28:13] Um, the microservice in like single product, you can have multiple microservices.
[28:19] Correct.
[28:20] So it can be one microservice and within an app or let's say, forget all of that product
[28:26] is our core that we are testing.
[28:28] So you have product within product.
[28:30] You have a concept maybe called as modules.
[28:34] So what modules exist within an app in modules in Aurora, for example, a module is planning,
[28:41] planning module.
[28:42] Then there is a demand, uh, then there is a demand supply protection module.
[28:46] Then there is something called a supply planning module.
[28:48] All these are different, different modules.
[28:51] And within modules you have functionalities maybe.
[28:53] Right.
[28:54] Uh, what type of functionalities you have saving as functionality.
[28:58] You have, uh, maybe like some standard filling form saving.
[29:03] You can define functionalities that are actions or functionalities or actions that we can define.
[29:07] Right.
[29:08] So filling a form, saving a button, saving, uh, saving an action, uh, or saving something is an, is a, is something that you can do.
[29:18] Or let's say you can have certain things like, um, um, resetting, uh, resetting a state.
[29:25] That is one form of an action or just navigation can be an action.
[29:29] Navigation to next, next screen can be an action.
[29:32] So for each module, you will have a set of UI actions or UI functionalities that we want to test.
[29:37] Think of it in that way.
[29:38] Then we basically want, then we basically within functionalities, you might have some components.
[29:42] Components are buttons.
[29:43] Uh, components are nav, nav headers, come buttons, some Chevrons, some, anything, any UI component.
[29:52] So if we can break down, uh, if we can break down metadata into this level, then what we can do is our search becomes easy.
[30:04] So why we are doing this is because if I am testing one component, for example, I need data or I need knowledge regarding this component.
[30:14] Essentially, if all my documents are tagged to a product or to any level of hierarchy, certain documents are,
[30:21] certain documents are only at the module level, maybe because they don't talk about a specific component.
[30:26] They just talk about a module and demand planning module UI will look like this.
[30:31] This will have these components.
[30:32] It is basically that document that knowledge itself is at a module level.
[30:36] Let's say certain things are component level.
[30:39] Maybe like it's talking about a save button.
[30:41] It is talking about certain functionality.
[30:44] It is talking about some page within a module.
[30:47] So by module can have multiple pages.
[30:49] So it's talking about a specific page within a module.
[30:51] Yeah.
[30:52] Right.
[30:53] Modules, pages, functionalities and actions.
[30:56] Uh, yeah, I do something like this.
[31:00] So first thing is if we are able to create this hierarchy and if you are able to create this
[31:06] metadata, that means every document should either be talked to a module or even like better is more granular functionality.
[31:15] Ideally, it should be at a functionality or an action or a component level.
[31:19] Uh, or it can, if you don't have that level of granularity in your document, it can be at a page level or it can be at a module level.
[31:26] Worst case, it will be at a product level.
[31:28] So everything, if you have this metadata extracted, no, uh, for the document each, whenever we are talking about a component, whenever we are talking about the user story, when you're talking about a screen, then we will know that what all documents corresponding to the screen.
[31:45] So page or screen or whatever I'll call this.
[31:48] So let's say I'm talking about a demand planning screen.
[31:51] So I know that there are some five, six documents that are tagged to with like, with the demand planning screen metadata.
[31:59] Right.
[32:00] So then I will directly use, I can easily fetch that.
[32:03] Uh, I can easily fetch that knowledge.
[32:06] Right.
[32:07] If I use this traditional vector embedding sensors, which you can still do, I'm not saying you should not do.
[32:13] If I use this traditional vector embeddings in search, then you are always relying on word meanings.
[32:19] Right.
[32:20] But you're not actually relying on actual data, but here, you know, actual hierarchy where semantic search or embedding search works is where you don't know what you're looking for.
[32:30] But here you already know in every time, what in document, in a set of documents, what you're looking for is for a product related document or for a screen related document or for a component related document or functional related documentation.
[32:44] That's what you're looking for.
[32:46] So you already know what you're looking for.
[32:47] It is not something very out of the box where you need embedding is within that functional related documentation.
[32:55] So if there are a lot of, lot of documents that point to that functionality, maybe you will use embeddings there, or maybe you will, if, if maybe there is an edge case where none of the documents are helping, then maybe none of the metadata is helping.
[33:10] Then maybe you use vector search.
[33:12] Otherwise, if you create this keywords or like, think of this as just keyword extraction, okay, metadata extraction, keyword extraction.
[33:20] If we extract the standard metadata, then our search becomes easy.
[33:24] When we are searching, all we need to search for is from that metadata.
[33:28] What we need to kind of look for is what we need to searching.
[33:31] So basically if there is a user story, that user story can also have metadata.
[33:36] For example, this user story will also have metadata that this is talking about this feature.
[33:40] This is talking about this product.
[33:42] This is talking about this, this talking about the screen or things like that.
[33:48] So all I need to do is see, this user story is talking about the screen.
[33:52] And here I know I have data for all the screens from these screens.
[33:56] I need to fetch the data for the screen that user story is talking about.
[34:00] And that's it.
[34:01] Like all the data I can pass it into context for generation.
[34:05] Yeah.
[34:06] Got it.
[34:09] So modules can be there and features.
[34:12] So something like this.
[34:15] Okay.
[34:16] So think of it like this.
[34:17] And, uh, functionalities action components are, yeah.
[34:22] So think of it like this.
[34:24] So bring, generate some synthetic data.
[34:27] I think, or you can have some data for Aurora.
[34:29] A lot of document.
[34:30] There is actually a lot of, lot of documentation on Aurora.
[34:32] What you can do is you can talk to [Teammate].
[34:35] We have created so much of documentation on Aurora for every screen screen.
[34:38] We have some UI documentation, some functionality documentation, and then we have some overall product documentation.
[34:48] So I think Aurora is the best actually.
[34:52] Figma files.
[34:53] We don't have in Aurora.
[34:54] That is the only thing.
[34:55] What you can do is you can take screenshots instead of Figma files.
[34:59] You can just take screenshots and you can use them as reference.
[35:02] Right?
[35:03] So you can try on that models.
[35:06] Uh, as these, like if you want models, [Developer] knows how to get models, but we already have access to models in Databricks or even bedrock.
[35:15] So you can use any of them and you can try.
[35:18] So I mean, can help you as the, uh, can help you to get access to models.
[35:22] Anyone can help.
[35:23] Okay.
[35:24] Yeah.
[35:25] Clear.
[35:26] No, like, is this fine?
[35:28] Yeah, fine.
[35:29] Hmm.
[35:30] Because if this is done, no, then everything else is kind of very straightforward because UI testing also right now, the UI testing module I built doesn't have any context.
[35:44] It is, it starts from zero.
[35:46] So it looks at the UI and figures out what to do.
[35:49] But if you have a pipeline like this, a good right pipeline like this.
[35:52] So the UI testing module will also have context.
[35:55] The same context will be shared for every, every other module we built, not just for test case generation.
[36:01] This will become foundation for our UI testing.
[36:03] This will become foundation for, uh, self-healing.
[36:07] I'll explain those other features, but everything will have the foundation of this right layer.
[36:13] Okay.
[36:14] Okay.
[36:15] Hmm.
[36:16] So if you need any help, you can also, uh, reach out to me like, or you can, you guys can talk internally, see how to do it.
[36:22] First create an approach.
[36:24] I think you will have some idea and then from there on, you can build.
[36:28] Okay.
[36:29] Okay.
[36:30] Okay.
[36:34] Okay.
[36:35] Is there anything else?
[36:42] Yeah.
[36:43] I got the idea.
[36:44] I will look through.
[36:45] Yeah.
[36:46] Uh, I'll just call this case generation.
[36:50] So you don't wait for us.
[36:52] This is this thing.
[36:53] You make sure you get the context and you start generating test cases and you start testing it.
[36:58] I'll just call it.
[36:59] I'll just call it.
[37:00] When, when it is built, it will add more context or it will, it will improve the accuracy.
[37:03] That's how we should see.
[37:04] Okay.
[37:05] Yeah.
[37:06] All right.
[37:07] I'll share this.
[37:10] Uh, let's create one, uh, share point.
[37:13] Uh, work with [Teammate] to create a share point for all the, okay.
[37:19] Okay.
[37:20] Okay.
[37:21] Okay.
[37:22] Let's put this in now.
[37:23] Hmm?
[37:24] For CC.
[37:25] For CC.
[37:26] Hmm.
[37:27] For CC.
[37:28] Yeah.
[37:29] Let's create one share point internal to manage.
[37:31] And then you can use from it.
[37:33] Okay.
[37:36] I'll talk to him.
[37:37] Okay.
[37:38] All right.
[37:39] Okay.
[37:40] Thanks.
[37:41] Bye.
[37:42] Okay.
[37:43] Thanks.
[37:44] Bye.
[37:45] Good night, everyone.
[37:46] Good night.
[37:47] Good night.
[37:48] Good night.
[37:49] Good night.

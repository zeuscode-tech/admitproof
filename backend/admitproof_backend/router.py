"""Small supervised multinomial Naive Bayes model; local fit, no network/model weights.
The model routes a natural-language question to bounded tools. It never decides admission.
"""
from __future__ import annotations
from collections import Counter, defaultdict
import math,re
from functools import lru_cache

EXAMPLES = {
    "language":[
        "What IELTS score do I need to qualify","My English test is Academic IELTS what are the minimum bands","My writing is 5.5 does each component pass","What is the English language requirement","Do they accept English proficiency certificates","Can I apply with IELTS six","What counts as proof of English level","Is the IELTS overall cutoff inclusive","Can I use previous education in English","Which band is required for speaking",
        "Какой нужен IELTS для поступления","Какой минимальный балл по английскому","Как проверить каждую секцию IELTS","Подходит ли мой балл по английскому языку"],
    "entrance":[
        "What subjects do I take for CSCA","Which entrance exams in math and physics are needed","Is chemistry or mathematics mandatory","What is the minimum CSCA score","Do I need both physics and math results","Are SAT scores a substitute for the entrance test","Does the assessment require a Chinese-language test","Can I submit the score later",
        "Какие предметы сдавать CSCA","Обязателен ли экзамен по математике и физике","Какие нужны вступительные экзамены"],
    "education":[
        "Is a Kyrgyz vocational college diploma accepted","Does my leaving certificate count as high school graduation","Do I have an equivalent secondary school qualification","Does a qualification from a technical college make me eligible","Will they accept my expected graduation certificate","What qualification is recognized for admission","Secondary education diploma school qualification",
        "Подходит ли диплом колледжа после девятого класса","Принимают ли мой аттестат","Какое образование нужно для поступления"],
    "fees":[
        "What is the tuition in CNY per year","How expensive are the annual course fees","Does my student budget cover university tuition","Compare yearly prices and the application fee","How much is the program for one academic year","Price of studying yearly tuition not living expenses","Are application fees refundable","How much does the degree cost",
        "Сколько стоит обучение в год","Хватит ли моего бюджета на обучение","Какая плата за заявку"],
    "funds":[
        "How much should my bank statement show","Is proof of funds the same as tuition","What deposit do I need in my bank account","Are bank savings proof for the application","Which financial proof documents does my sponsor need","What bank balance or statement do I have to prove","How many months of statements are required","Is the amount in my account a fee","Does a deposit of five thousand mean tuition",
        "Сколько денег должно быть на банковском счете","Что подтверждает выписка из банка","Обязателен ли депозит на счету"],
    "funding":[
        "Does IELTS guarantee a scholarship","What is the competitive scholarship amount","Do I win a grant with this score","Is there a stipend or tuition waiver","What merit conditions are used for aid","Is funding automatic for admitted applicants","Where are scholarship deadlines and stipend amounts","Will the grant cover my tuition",
        "Гарантирует ли IELTS грант","Какие условия получения стипендии","Мне точно дадут финансирование"],
    "documents":[
        "Which application documents must I prepare","List the paperwork translations and transcripts","Does the admissions office need certified copies","What forms medical checks and letters are required","Can I upload a notarized certificate","Which checklist of supporting documents do you have",
        "Какие нужны документы для подачи","Список справок переводов и выписок","Как собрать пакет документов"],
    "deadline":[
        "When is the application deadline","What date do applications close","When must I submit my paperwork","Can I still submit after the closing date","Is the application open in March","When is the entry window for Fall",
        "Какой дедлайн подачи","До какого числа принимают заявки","Когда заканчивается прием документов"],
    "overview":[
        "Compare the five computer science programs","Which university should I shortlist","Which programs match my profile","Give me an overview of all admissions requirements","What can this agent compare for my intake","Compare my options for Fall 2027","Show me the entire comparison","What additional information do you need to decide",
        "Сравни все пять университетов","Какие вузы подходят мне","Покажи все требования"],
}
STOP=set("a an the are is do did does i am of and or to for in on with can be will what which my мне ли и в по на для у какой какие".split())
def toks(text):
    return [x for x in re.findall(r"[a-zа-яё]+(?:'[a-z]+)?|\d+(?:\.\d+)?",text.casefold()) if x not in STOP]
class Router:
    def __init__(self,examples=EXAMPLES):
        self.features=defaultdict(Counter)
        self.prior={}
        self.vocab=set()
        for label,lines in examples.items():
            self.prior[label]=len(lines)
            for s in lines:self.features[label].update(toks(s))
            self.vocab.update(self.features[label])
    def predict(self,q):
        words=[w for w in toks(q) if w in self.vocab]
        if not words:return None,0.0
        scores={}
        for k,counts in self.features.items():
            denom=sum(counts.values())+len(self.vocab)
            # Equal intent prior: training-set lengths are not real deployment prevalences.
            scores[k]=sum(math.log((counts[w]+1)/denom) for w in words)
        peak=max(scores.values())
        weights={k: math.exp(v-peak) for k,v in scores.items()}
        ranked=sorted(weights,key=weights.get,reverse=True)
        conf=weights[ranked[0]]/sum(weights.values())
        if conf<0.32 or weights[ranked[0]]<1.35*weights[ranked[1]]:return None,round(conf,4)
        return ranked[0],round(conf,4)

@lru_cache(maxsize=1)
def router():
    return Router()

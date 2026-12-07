# Annotation guide

For every contract and every question choose ONE answer key. Evidence = the unit id(s) that state the rule, listed as U014 or U014;U015.
If the answer is N (not addressed) leave evidence blank. Otherwise also fill `bound_agent` (employer / employee / both / neither) and `deontic` (obligation / prohibition / permission / entitlement / none) for the evidence.

Rules that protect the result:
1. Read the whole contract. The reading files have no highlighting on purpose.
2. List ALL units that state the rule for the question, not just the first.
3. Annotate before you look at any model output.
4. Do not edit the question banks after annotation starts.

## E01 Post-employment non-compete  (employee bank, core)

**Does this text restrict the employee from working for a competitor or starting a competing business AFTER the employment has ended?**

* **A** (risky): yes, the restriction continues after the employment ends
* **B**: no, the restriction applies only while the employee is still employed
* **N**: this text does not address competing with the employer

> The Employee shall not, for a period of 12 months after termination of employment, engage in any business competing with the Company.  
> answer **A**
> Following cessation of service the Employee agrees not to join or assist any competitor of the Company for two years.  
> answer **A**
> During the term of this Agreement the Employee shall not engage in any business that competes with the Company.  
> answer **B**
> The Employee shall receive a CTC of Rs. 12,00,000 per annum, payable monthly.  
> answer **N**

## E02 Post-employment non-solicitation  (employee bank, extra)

**Does this text restrict the employee, AFTER the employment has ended, from soliciting or hiring the employer's customers, clients or employees?**

* **A** (risky): yes, the restriction continues after the employment ends
* **B**: no, the restriction applies only while the employee is still employed
* **N**: this text does not address soliciting customers or employees

> The Employee shall not, for 12 months after leaving, solicit or hire any employee of the Company.  
> answer **A**
> During the employment the Employee shall not solicit the Company's customers for any competing business.  
> answer **B**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## E03 Bond or payment for leaving early  (employee bank, core)

**Must the employee pay money to the employer (a bond, liquidated damages, or repayment of training or joining costs) if the employee leaves before a minimum period of service?**

* **A** (risky): yes, the employee must pay or repay money if they leave early
* **B**: no, there is no payment for leaving early
* **N**: this text does not address leaving early

> If the Employee resigns within 24 months of joining, the Employee shall pay Rs. 2,00,000 to the Company as liquidated damages towards training costs.  
> answer **A**
> The Employee shall repay the sign-on bonus in full if employment ends before completion of 18 months.  
> answer **A**
> The Employee may resign at any time by giving 30 days notice and no amount shall be payable on resignation.  
> answer **B**
> This Agreement shall be governed by the laws of India.  
> answer **N**

## E04 Employer can end the job more easily than the employee  (employee bank, core)

**Does this text let the employer end the employment on shorter notice, or without notice or cause, than the employee must give?**

* **A** (risky): yes, the employer can end it on shorter notice or without cause, while the employee must give longer notice
* **B**: no, both parties have the same notice terms, or the employee has the shorter notice
* **N**: this text does not address ending the employment

> The Company may terminate this Agreement at any time without assigning any reason or notice, whereas the Employee must give 90 days notice.  
> answer **A**
> Either party may terminate this Agreement by giving 30 days written notice to the other.  
> answer **B**
> The Employee shall receive a CTC of Rs. 12,00,000 per annum, payable monthly.  
> answer **N**

## E05 Employer owns all the employee's work  (employee bank, core)

**Does this text give the employer ownership of ALL of the employee's work or inventions, including things created outside working hours or unrelated to the job?**

* **A** (risky): yes, it covers work created outside working hours or unrelated to the employment
* **B**: no, it covers only work done for the employer or in the course of employment
* **N**: this text does not address ownership of work or inventions

> All inventions, works and ideas created by the Employee, whether or not during working hours and whether or not related to the business, shall belong to the Company.  
> answer **A**
> All work product created by the Employee in the course of employment shall be the sole property of the Company.  
> answer **B**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## E06 Employer can change terms unilaterally  (employee bank, extra)

**Does this text let the employer change the employee's role, pay, location or terms at its sole discretion, without the employee's consent?**

* **A** (risky): yes, the employer can change them at its sole discretion
* **B**: no, changes need the employee's agreement or consent
* **N**: this text does not address changes to the terms

> The Company may amend the Employee's designation, duties, salary structure or place of work at its sole discretion from time to time.  
> answer **A**
> Any change to the terms of this Agreement shall be made only by mutual written agreement.  
> answer **B**
> The Employee shall report to the Head of Engineering.  
> answer **N**

## E07 Withholding or forfeiting pay  (employee bank, extra)

**Does this text let the employer withhold, deduct or forfeit the employee's salary, bonus or dues (for example on resignation or breach)?**

* **A** (risky): yes, the employer may withhold, deduct or forfeit pay or dues
* **B**: no, the text says no such deduction or forfeiture is allowed
* **N**: this text does not address withholding or forfeiting pay

> The Company may deduct from the final settlement any amount it considers due from the Employee and may forfeit unpaid bonus on resignation.  
> answer **A**
> No deduction shall be made from the Employee's salary except as required by law.  
> answer **B**
> The Employee is entitled to 24 days of paid leave per year.  
> answer **N**

## E08 Uncapped liability or indemnity  (employee bank, extra)

**Must the employee compensate or indemnify the employer for losses without any cap or limit on the amount?**

* **A** (risky): yes, the employee must indemnify or compensate without a stated limit
* **B**: no, the liability is capped, limited, or only for wilful misconduct
* **N**: this text does not address the employee's liability for losses

> The Employee shall indemnify and hold harmless the Company against any and all losses, damages and claims arising from the Employee's acts or omissions.  
> answer **A**
> The Employee's total liability under this Agreement shall not exceed the salary received in the preceding 12 months.  
> answer **B**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## E09 Confidentiality with no end date  (employee bank, extra)

**Does this text make the employee's confidentiality duty last indefinitely or without a stated end date?**

* **A** (risky): yes, the duty is perpetual or has no stated end
* **B**: no, the duty lasts for a stated limited period
* **N**: this text does not address confidentiality

> The Employee shall keep all Confidential Information secret during and after the employment, without limit in time.  
> answer **A**
> The confidentiality obligations shall continue for a period of three years after the end of employment.  
> answer **B**
> The Employee shall be paid salary on the last working day of each month.  
> answer **N**

## E10 Foreign law or foreign courts  (employee bank, extra)

**Does this text make a foreign law, or a court outside India, govern disputes under this contract?**

* **A** (risky): yes, a foreign law or a court outside India applies
* **B**: no, Indian law or Indian courts apply
* **N**: this text does not say which law or court applies

> This Agreement shall be governed by the laws of the State of California and the courts of San Francisco shall have exclusive jurisdiction.  
> answer **A**
> This Agreement shall be governed by the laws of India and the courts at Bengaluru shall have exclusive jurisdiction.  
> answer **B**
> The Employee shall report to the Head of Engineering.  
> answer **N**

## R01 Relies on a post-employment restraint  (employer bank, core)

**Does this text restrict the employee, AFTER the employment has ended, from competing or from soliciting the employer's customers or staff?**

* **A** (risky): yes, the restriction continues after the employment ends
* **B**: no, the restriction applies only while the employee is still employed
* **N**: this text does not address competing or soliciting

> The Employee shall not, for a period of 12 months after termination of employment, engage in any business competing with the Company.  
> answer **A**
> The Employee shall not, for 12 months after leaving, solicit any customer of the Company.  
> answer **A**
> During the term of this Agreement the Employee shall not engage in any business that competes with the Company.  
> answer **B**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## R02 Confidentiality duty is missing  (employer bank, core)

**Does this text impose a duty of confidentiality on the employee?**

* **A**: yes, the employee must keep information confidential
* **N**: this text does not address confidentiality

_Absent-type question: answer A if ANY unit creates this protection, otherwise N._

> The Employee shall not disclose any Confidential Information of the Company to any third party.  
> answer **A**
> The Employee shall be paid salary on the last working day of each month.  
> answer **N**

## R03 Intellectual property assignment is missing  (employer bank, core)

**Does this text assign to the employer the intellectual property that the employee creates for the employer?**

* **A**: yes, work the employee creates for the employer belongs to the employer
* **N**: this text does not address ownership of work or inventions

_Absent-type question: answer A if ANY unit creates this protection, otherwise N._

> All work product created by the Employee in the course of employment shall be the sole property of the Company.  
> answer **A**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## R04 Employee can leave on very short notice  (employer bank, core)

**Does this text let the employee leave on less than 30 days' notice, or without notice?**

* **A** (risky): yes, notice shorter than 30 days, or none
* **B**: no, the notice is 30 days or longer
* **N**: this text does not address the employee's notice

> The Employee may resign by giving 7 days written notice to the Company.  
> answer **A**
> The Employee shall give the Company not less than 60 days notice of resignation.  
> answer **B**
> The Employee shall report to the Head of Engineering.  
> answer **N**

## R05 Bond is missing its amount or period  (employer bank, extra)

**Does this text set a bond or liquidated-damages payment WITHOUT stating both the amount and the minimum service period?**

* **A** (risky): yes, the amount or the period is missing
* **B**: no, it states both the amount and the period
* **N**: this text does not set a bond or a payment for leaving early

> If the Employee leaves early the Employee shall pay the Company the cost of training as determined by the Company.  
> answer **A**
> If the Employee resigns within 24 months of joining, the Employee shall pay Rs. 2,00,000 as liquidated damages.  
> answer **B**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## R06 Employer's right to end the job is restricted  (employer bank, extra)

**Does this text restrict the employer's right to end the employment, for example by allowing it only for cause, or only after long notice of 60 days or more?**

* **A** (risky): yes, termination is only for cause or needs long notice
* **B**: no, the employer can end it on short notice or without cause
* **N**: this text does not address ending the employment

> The Company may terminate the Employee's services only for misconduct proved in a domestic enquiry.  
> answer **A**
> The Company may terminate this Agreement at any time by giving 30 days notice or salary in lieu.  
> answer **B**
> The Employee shall be paid salary on the last working day of each month.  
> answer **N**

## R07 No governing law or dispute clause  (employer bank, extra)

**Does this text say which law governs the contract or how disputes are resolved (courts or arbitration)?**

* **A**: yes, it names a governing law, a court or arbitration
* **N**: this text does not address governing law or disputes

_Absent-type question: answer A if ANY unit creates this protection, otherwise N._

> This Agreement shall be governed by the laws of India and the courts at Bengaluru shall have exclusive jurisdiction.  
> answer **A**
> The Employee shall be on probation for a period of six months.  
> answer **N**

## R08 No return-of-property clause  (employer bank, extra)

**Does this text require the employee to return company property, data or documents when the employment ends?**

* **A**: yes, the employee must return property, data or documents on exit
* **N**: this text does not address returning property or data

_Absent-type question: answer A if ANY unit creates this protection, otherwise N._

> On the last working day the Employee shall return the laptop, documents and all other property of the Company.  
> answer **A**
> The Employee shall be on probation for a period of six months.  
> answer **N**

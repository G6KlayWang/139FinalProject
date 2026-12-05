# Run from any working directory: Rscript /path/to/139FinalProject/milestone5/analysis.R
args <- commandArgs(FALSE)
self <- sub('^--file=', '', args[grepl('^--file=', args)])
root <- if(length(self)) dirname(dirname(normalizePath(self))) else normalizePath('.')
source(file.path(root,'milestone3','analysis.R'))
out <- file.path(root,'milestone5','outputs'); dir.create(out,recursive=TRUE,showWarnings=FALSE)
a <- run_milestone_analysis(root, file.path(out,'baseline'))
d <- a$data
save_table <- function(x,nm) write.csv(x,file.path(out,paste0(nm,'.csv')),row.names=FALSE)
f1 <- ts_pct ~ back_to_back + age_centered + home + position + season
f2 <- update(f1,.~.+back_to_back:age_centered)
f3 <- update(f2,.~.+I(age_centered^2)+back_to_back:I(age_centered^2))
# Planned mean-model extensions; sensitivity analyses are not alternative significance searches.
models <- list(M1=lm(f1,d), M2=lm(f2,d), M3=lm(f3,d))
samples <- list(M1=d,M2=d,M3=d)
add_fit <- function(nm,dat,weighted=FALSE,formula=f2) {
 samples[[nm]] <<- dat
 models[[nm]] <<- if(weighted) lm(formula,dat,weights=shooting_opportunities) else lm(formula,dat)
}
add_fit('WLS',d,TRUE)
add_fit('Attempts5',subset(d,shooting_opportunities>=5))
add_fit('NoOpeners',subset(d,season_opener==0))
add_fit('SinglePosition',subset(d,position_hybrid==0))
add_fit('TeamOpponent',d,formula=update(f2,.~.+factor(team_id)+factor(opponent_id)))
# Cook's distance is a flag, not a deletion rule for the primary analysis.
add_fit('Influence',d[cooks.distance(models$M2)<=4/nrow(d),])
Vs <- list(); dfs <- c(); coeff <- list(); fit <- list()
for(nm in names(models)) {
 m <- models[[nm]]; z <- samples[[nm]]
 V <- sandwich::vcovCL(m,cluster=z[c('player_id','game_id')],type='HC1',cadjust=TRUE,multi0=FALSE,fix=FALSE)
 ev <- min(eigen(V,symmetric=TRUE,only.values=TRUE)$values)
 if(ev < -1e-10) stop(paste('Non-PSD covariance:',nm,ev))
 Vs[[nm]] <- V; df <- min(length(unique(z$player_id)),length(unique(z$game_id)))-1;dfs[nm]<-df
 b <- coef(m);se<-sqrt(diag(V));q<-qt(.975,df)
 coeff[[nm]]<-data.frame(model=nm,term=names(b),estimate=b,se=se,lower=b-q*se,upper=b+q*se,p=2*pt(-abs(b/se),df),df=df)
 fit[[nm]]<-data.frame(model=nm,n=nobs(m),players=length(unique(z$player_id)),games=length(unique(z$game_id)),r2=summary(m)$r.squared,adj_r2=summary(m)$adj.r.squared,rmse=sqrt(mean(resid(m)^2)),min_eigenvalue=ev)
}
co<-do.call(rbind,coeff);save_table(co,'coefficients');save_table(do.call(rbind,fit),'model_fit')
wald <- function(nm,terms,label) {
 b<-coef(models[[nm]])[terms];v<-Vs[[nm]][terms,terms,drop=FALSE];q<-length(b)
 F<-drop(t(b)%*%solve(v,b))/q
 data.frame(comparison=label,model=nm,terms=paste(terms,collapse=';'),F=F,df1=q,df2=dfs[nm],p=pf(F,q,dfs[nm],lower.tail=FALSE))
}
w<-rbind(wald('M2','back_to_back:age_centered','Linear age modification'),
 wald('M3',c('I(age_centered^2)','back_to_back:I(age_centered^2)'),'Two added quadratic terms'),
 wald('M3',c('back_to_back:age_centered','back_to_back:I(age_centered^2)'),'All age modification in M3'))
save_table(w,'wald_tests')
contrast <- function(nm,age) {
 m<-models[[nm]];v<-setNames(rep(0,length(coef(m))),names(coef(m)));v['back_to_back']<-1
 if('back_to_back:age_centered'%in%names(v))v['back_to_back:age_centered']<-age-28
 if('back_to_back:I(age_centered^2)'%in%names(v))v['back_to_back:I(age_centered^2)']<-(age-28)^2
 b<-sum(v*coef(m));se<-sqrt(drop(t(v)%*%Vs[[nm]]%*%v));q<-qt(.975,dfs[nm])
 data.frame(model=nm,age=age,estimate=b,se=se,lower=b-q*se,upper=b+q*se)
}
ct<-do.call(rbind,lapply(names(models),function(nm)do.call(rbind,lapply(c(22,28,34),function(age)contrast(nm,age)))))
save_table(ct,'age_contrasts')
# Correlations are descriptive: no row-independent correlation p-values.
vars<-c('ts_pct','age_years','back_to_back','home','shooting_opportunities','minutes')
for(method in c('pearson','spearman')) {
 cm<-cor(d[vars],method=method);write.csv(cm,file.path(out,paste0('correlation_',method,'.csv')))
}
X<-model.matrix(models$M2)[,-1];vif<-sapply(seq_len(ncol(X)),function(j)1/(1-summary(lm(X[,j]~X[,-j]))$r.squared))
save_table(data.frame(term=colnames(X),vif=vif),'design_vif')
m<-models$M2;r<-resid(m);f<-fitted(m)
ord<-order(d$player_id,d$season,d$game_date);z<-d[ord,];rr<-r[ord]
ix<-which(z$player_id[-1]==z$player_id[-nrow(z)] & z$season[-1]==z$season[-nrow(z)])+1
lagcor<-cor(rr[ix],rr[ix-1])
bands<-cut(d$shooting_opportunities,c(0,1,5,10,Inf),include.lowest=TRUE)
spread<-do.call(rbind,lapply(levels(bands),function(g)data.frame(band=g,n=sum(bands==g),residual_sd=sd(r[bands==g]),mean_residual=mean(r[bands==g]))))
save_table(spread,'residual_spread')
metrics<-data.frame(metric=c('lag1_within_player_season','lag_pairs','max_cook','max_leverage','cook_gt_4_n','ts_above_one','max_vif','min_fitted','max_fitted','residual_skewness','residual_kurtosis'),value=c(lagcor,length(ix),max(cooks.distance(m)),max(hatvalues(m)),sum(cooks.distance(m)>4/nrow(d)),sum(d$ts_pct>1),max(vif),range(f),mean((r/sd(r))^3),mean((r/sd(r))^4)))
save_table(metrics,'diagnostics')
# Formal variance diagnostic with clustered uncertainty rather than IID BP p-values.
vd<-d;vd$r2<-r^2;vd$log_volume<-log(vd$shooting_opportunities)
vm<-lm(r2~log_volume+back_to_back+age_centered+home+position+season,vd)
vV<-sandwich::vcovCL(vm,cluster=vd[c('player_id','game_id')],type='HC1',cadjust=TRUE,multi0=FALSE)
vb<-coef(vm)['log_volume'];vs<-sqrt(vV['log_volume','log_volume'])
save_table(data.frame(term='log_volume',estimate=vb,se=vs,p=2*pt(-abs(vb/vs),dfs['M2'])),'variance_diagnostic')
fig<-file.path(out,'figures');dir.create(fig,showWarnings=FALSE)
pdf(file.path(fig,'eda.pdf'),width=8,height=6);plot_eda(a);dev.off()
# Diagnostics use the season-adjusted interaction model.
a_diag<-a;a_diag$models$baseline<-models$M2
pdf(file.path(fig,'diagnostics.pdf'),width=8,height=6);plot_diagnostics(a_diag);dev.off()
pdf(file.path(fig,'age_contrast.pdf'),width=7,height=4)
curve<-do.call(rbind,lapply(seq(19,41,length.out=150),function(x)contrast('M2',x)))
a_curve<-a;a_curve$contrast_curve<-curve;plot_age_contrast(a_curve);dev.off()
pdf(file.path(fig,'correlation.pdf'),width=7,height=5)
cm<-cor(d[vars]); labs<-c('TS','Age','Back-to-back','Home','Shot volume','Minutes')
par(mar=c(6,6,1,1));image(1:6,1:6,cm,zlim=c(-1,1),col=colorRampPalette(c('#a7543d','white','#28688c'))(101),axes=FALSE,xlab='',ylab='')
axis(1,1:6,labs,las=2);axis(2,1:6,labs,las=2)
for(i in 1:6)for(j in 1:6)text(i,j,sprintf('%.2f',cm[i,j]),cex=.85)
dev.off()
pdf(file.path(fig,'influence.pdf'),width=8,height=4)
par(mfrow=c(1,2),mar=c(4,4,2,1));plot(hatvalues(m),cooks.distance(m),pch=16,cex=.2,col='#28688c',xlab='Leverage',ylab="Cook's distance");abline(h=4/nrow(d),lty=2)
plot(rr[ix-1]*100,rr[ix]*100,pch=16,cex=.2,col=adjustcolor('#28688c',.08),xlab='Previous appearance residual (pp)',ylab='Next appearance residual (pp)');abline(lm(rr[ix]~rr[ix-1]),col='#a7543d');dev.off()
writeLines(capture.output(sessionInfo()),file.path(out,'sessionInfo.txt'))
# All paper numbers are generated from executed fits.
fmt<-function(x,k=3)formatC(x,format='f',digits=k)
pfmt<-function(x)ifelse(x<.001,'$<0.001$',fmt(x))
texdir<-file.path(root,'milestone5','paper','tables');dir.create(texdir,recursive=TRUE,showWarnings=FALSE)
tex_table<-function(header,rows,file,align)writeLines(c(paste0('\\begin{tabular}{',align,'}'),'\\toprule',paste0(paste(header,collapse=' & '),' \\\\'),'\\midrule',apply(rows,1,function(x)paste0(paste(x,collapse=' & '),' \\\\')),'\\bottomrule','\\end{tabular}'),file.path(texdir,file))
sel<-co[co$model%in%c('M1','M2','M3','WLS') & co$term%in%c('back_to_back','back_to_back:age_centered','I(age_centered^2)','back_to_back:I(age_centered^2)'),]
nice<-c(back_to_back='Back-to-back', 'back_to_back:age_centered'='B2B $\\times$ age', 'I(age_centered^2)'='Age squared','back_to_back:I(age_centered^2)'='B2B $\\times$ age squared')
tex_table(c('Model','Term','Estimate (pp)','95\\% CI','p'),cbind(sel$model,unname(nice[sel$term]),fmt(100*sel$estimate),paste0('[',fmt(100*sel$lower),', ',fmt(100*sel$upper),']'),pfmt(sel$p)),'coefficients.tex','llrrr')
sel<-ct[ct$age==28,]
tex_table(c('Analysis','N','B2B at age 28 (pp)','95\\% CI'),cbind(sel$model,sapply(sel$model,function(n)nobs(models[[n]])),fmt(100*sel$estimate),paste0('[',fmt(100*sel$lower),', ',fmt(100*sel$upper),']')),'sensitivity.tex','lrrr')
fi<-do.call(rbind,fit)[1:3,]
tex_table(c('Model','N','$R^2$','Adjusted $R^2$','RMSE (pp)'),cbind(fi$model,fi$n,fmt(fi$r2,5),fmt(fi$adj_r2,5),fmt(100*fi$rmse,3)),'fit.tex','lrrrr')
sel<-ct[ct$model=='M2',]
tex_table(c('Age','B2B difference (pp)','95\\% CI'),cbind(sel$age,fmt(100*sel$estimate),paste0('[',fmt(100*sel$lower),', ',fmt(100*sel$upper),']')),'contrasts.tex','rrr')
ns<-a$tables$numeric_raw;ns<-ns[ns$variable%in%c('ts_pct','age_years','minutes','rest_days','shooting_opportunities'),]
tex_table(c('Variable','Missing','Mean','Median','SD','IQR'),cbind(gsub('_','\\\\_',ns$variable),ns$missing,fmt(ns$mean),fmt(ns$median),fmt(ns$sd),fmt(ns$IQR)),'descriptive.tex','lrrrrr')
cat('Completed',length(models),'models on',nrow(d),'eligible appearances.\n');print(w);print(metrics)

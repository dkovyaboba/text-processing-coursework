% Стилевой файл для оформления курсовой работы
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{timcw}[2026/12/20 v2.1 Coursework class]
\LoadClass[14pt]{extreport}

\RequirePackage[a4paper,left=30mm,right=10mm,top=20mm,bottom=25mm]{geometry}
\RequirePackage{fontspec}
\RequirePackage{polyglossia}
\RequirePackage{misccorr}
\RequirePackage{indentfirst}
\RequirePackage{graphicx}
\RequirePackage{setspace}
\RequirePackage{titlesec}
\RequirePackage{tocloft}
\RequirePackage{enumitem}
\RequirePackage{fvextra}
\RequirePackage{needspace}

\defaultfontfeatures{Ligatures=TeX}
% Единый шрифт всего документа, включая кириллицу.
\setmainfont[Script=Cyrillic]{Times New Roman}
% Отдельная команда нужна для титульного листа; использует ту же гарнитуру.
\newfontfamily\titlefont[Script=Cyrillic]{Times New Roman}
\setdefaultlanguage{russian}
\onehalfspacing

% Компактные списки: одинарный интервал и минимальные вертикальные отступы.
\setlist{nosep, topsep=0.25\baselineskip, partopsep=0pt, parsep=0pt,
  before=\setstretch{1}, after=\setstretch{1}}

% Нумерованные листинги исходного кода.
\DefineVerbatimEnvironment{codeblock}{Verbatim}{
  fontsize=\small, numbers=left, numbersep=6pt, frame=single,
  framesep=3mm, breaklines=true, breaksymbolleft={},
  commandchars=\\\\\{\}}

\DefineVerbatimEnvironment{codeblock}{Verbatim}{fontsize=\small, breaklines, frame=single, numbers=left, numbersep=6pt}

% Нумерация разделов без фиктивного нулевого уровня.
\renewcommand\thesection{\thechapter.\arabic{section}}
\renewcommand\thesubsection{\thesection.\arabic{subsection}}
\renewcommand\thesubsubsection{\thesubsection.\arabic{subsubsection}}

% Заголовки глав
\renewcommand{\chaptername}{Глава}
\titleformat{\chapter}
  {\fontsize{16pt}{16pt}\bfseries\centering}
  {\chaptername\ \thechapter.}
  {1em}
  {}

% Оглавление
\AddToHook{begindocument/end}{%
  \renewcommand{\contentsname}{Содержание}%
}
\renewcommand{\cfttoctitlefont}{\hfill\normalfont\Large\bfseries}
\renewcommand{\cftaftertoctitle}{\hfill\mbox{}}
\renewcommand{\cftchappresnum}{Глава~}
\renewcommand{\cftchapaftersnum}{.\\ }
\renewcommand{\cftchapleader}{\cftdotfill{\cftdotsep}}
\renewcommand{\cftsecleader}{\cftdotfill{\cftdotsep}}
\renewcommand{\cftsubsecleader}{\cftdotfill{\cftdotsep}}
\renewcommand{\cftchapfont}{\bfseries}
\renewcommand{\cftchappagefont}{\bfseries}
\setlength{\cftbeforechapskip}{0.65em}
\setlength{\cftbeforesecskip}{0.15em}
\setlength{\cftbeforesubsecskip}{0pt}
\newlength{\tocchaplen}
\settowidth{\tocchaplen}{Глава~100.\ \ }
\setlength{\cftchapnumwidth}{\tocchaplen}

% Заголовки разделов
\makeatletter
\renewcommand\section{%
  \@startsection{section}{1}{\z@}%
    {-3.5ex \@plus -1ex \@minus -.2ex}%
    {2.3ex \@plus .2ex}%
    {\centering\bfseries}%
}
\renewcommand\@biblabel[1]{#1.}
\makeatother

% Служебные команды для ненумерованных частей
\newcommand{\centeredrefname}{%
  \renewcommand\bibname{\centering Список использованных источников}%
}
\newcommand{\intro}{%
  \addcontentsline{toc}{chapter}{Введение}%
  \chapter*{Введение}%
}
\newcommand{\conclusion}{%
  \addcontentsline{toc}{chapter}{Заключение}%
  \chapter*{Заключение}%
}
\newcommand{\applications}{%
  \addcontentsline{toc}{chapter}{Приложения}%
  \chapter*{Приложения}%
}

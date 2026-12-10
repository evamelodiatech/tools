/**
 * @package     Joomla.Site
 * @subpackage  mod_pubmed_feed
 * @author      Eva Melodia
 * @copyright   Copyright (c) 2026 Eva Melodia. All rights reserved.
 * @license     MIT License
 */
<?php
defined('_JEXEC') or die;

$safeKeywords = htmlspecialchars((string) ($masterKey ?? ''), ENT_QUOTES, 'UTF-8');
?>
<div class="mod-pubmed-feed" style="border: 1px solid #dee2e6; border-radius: 6px; overflow: hidden; background-color: #ffffff; margin: 1.5rem 0; box-shadow: 0 1px 3px rgba(0,0,0,0.04);">
    <div class="table-responsive" style="margin: 0;">
        <table class="table table-striped table-hover table-sm" style="margin-bottom: 0;">
            <thead style="background-color: #f1f3f5;">
                <tr>
                    <th style="border-top: none;">Data</th>
                    <th style="border-top: none;">Titolo dello studio</th>
                    <th style="border-top: none;">Autori</th>
                    <th style="border-top: none;">Rivista</th>
                </tr>
            </thead>
            <tbody>
                <?php foreach ($articles as $row): ?>
                    <?php
                    $pmid    = htmlspecialchars((string) ($row['pmid'] ?? ''), ENT_QUOTES, 'UTF-8');
                    $titolo  = htmlspecialchars((string) ($row['titolo'] ?? ''), ENT_QUOTES, 'UTF-8');
                    $autori  = htmlspecialchars((string) ($row['autori'] ?? ''), ENT_QUOTES, 'UTF-8');
                    $rivista = htmlspecialchars((string) ($row['rivista'] ?? ''), ENT_QUOTES, 'UTF-8');
                    $data    = htmlspecialchars((string) ($row['data'] ?? ''), ENT_QUOTES, 'UTF-8');
                    $link    = htmlspecialchars((string) ($row['link'] ?? '#'), ENT_QUOTES, 'UTF-8');
                    ?>
                    <tr itemprop="mentions" itemscope itemtype="https://schema.org/ScholarlyArticle">
                        <td style="white-space: nowrap;">
                            <time itemprop="datePublished"><?php echo $data; ?></time>
                        </td>
                        <td>
                            <a href="<?php echo $link; ?>"
                               itemprop="url sameAs"
                               target="_blank"
                               rel="noopener noreferrer">
                                <span itemprop="headline name"><?php echo $titolo; ?></span>
                            </a>
                            <?php if ($pmid !== ''): ?>
                                <meta itemprop="identifier" content="PMID:<?php echo $pmid; ?>">
                            <?php endif; ?>
                        </td>
                        <td>
                            <span itemprop="author"><?php echo $autori; ?></span>
                        </td>
                        <td>
                            <em itemprop="isPartOf"><?php echo $rivista; ?></em>
                        </td>
                    </tr>
                <?php endforeach; ?>
            </tbody>
        </table>
    </div>
    <div style="font-size: 12px !important; line-height: 1.4 !important; background-color: #f8f9fa; border-top: 1px solid #dee2e6; padding: 0.6rem 0.85rem; color: #495057;">
        <em><strong>ATTENZIONE:</strong> Elenco generato automaticamente tramite interrogazione diretta a PubMed (NCBI) sulle parole chiave <strong>«<?php echo $safeKeywords; ?>»</strong> correlate al tema trattato, a solo scopo di monitoraggio della letteratura scientifica recente.</em>
    </div>
</div>